"""Fixed registry executor. Durable queue works with or without n8n/Ollama."""
import json,os,sys,subprocess,threading,time,tempfile,urllib.request,smtplib,ssl
from pathlib import Path
from email.message import EmailMessage
from .store import Store
from .registry import TOOLS
from .career import OUTPUTS as CAREER_OUTPUTS
from .application import OUTPUTS as APPLICATION_OUTPUTS, REQUIRED as APPLICATION_REQUIRED, digest as application_digest
ALLOWED_OUTPUTS={"validation.json","technical-description.csv","technical-description.pdf","map-sheets.pdf","technical-description.qgz","layers.gpkg","project-bundle.zip"}
class Coordinator:
    def __init__(self,root,roots,embedded_scheduler=True):
        self.root=Path(root).resolve();self.roots=[str(Path(r).resolve(strict=True)) for r in roots];self.store=Store(self.root)
        self.embedded_scheduler=embedded_scheduler;self.wakeup=threading.Event();self.stopping=threading.Event()
        self.thread=None;self.store.recover()
        self.tmp=self.root/"jobs";self.tmp.mkdir(exist_ok=True);(self.root/"outputs").mkdir(exist_ok=True)
    def start(self):
        self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start()
    def tick(self):self.wakeup.set()
    def stop(self):self.stopping.set();self.wakeup.set()
    def loop(self):
        while not self.stopping.is_set():
            self.wakeup.wait(2 if self.embedded_scheduler else None);self.wakeup.clear()
            for id in self.store.overdue(): self.notify(id,"deadline reached")
            while not self.stopping.is_set():
                row=self.store.claim()
                if not row:break
                self.execute(row)
    def run_qgis(self,row,job,mode,out):
        # Python executable is the verified QGIS environment selected at installation.
        file=self.tmp/(row["id"]+".json");file.write_text(json.dumps(job,ensure_ascii=False),encoding="utf-8")
        cmd=[sys.executable,"-m","personal_agents.qgis_worker",mode,str(file),str(out)]
        self.store.log(row["id"],"Launching registered PyQGIS worker")
        try:
            log_file=self.tmp/(row["id"]+".log")
            with log_file.open("w",encoding="utf-8") as f:
                proc=subprocess.Popen(cmd,cwd=str(Path(__file__).resolve().parents[1]),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
                timer=threading.Timer(1800,proc.kill);timer.start()
                try:
                    for i,line in enumerate(proc.stdout):
                        f.write(line);f.flush()
                        if i<250:self.store.log(row["id"],line.strip())
                    rc=proc.wait()
                finally:timer.cancel()
            if rc: raise RuntimeError("PyQGIS worker failed; see task logs. Confirm QGIS environment and input geometry.")
        finally:file.unlink(missing_ok=True)
    def execute(self,row):
        id=row["id"];tool=row["tool"];output=None;notify_completion=True
        try:
            if tool=="catalog_scan":
                out=self.tmp/(id+"-catalog.json");self.run_qgis(row,{"roots":self.roots},"catalog",out)
                c=json.loads(out.read_text(encoding="utf-8"));self.store.replace_catalog(c["datasets"])
                self.store.log(id,f"Cataloged {len(c['datasets'])} datasets; {len(c['errors'])} errors")
                for e in c["errors"][:20]:self.store.log(id,e["error"])
                out.unlink(missing_ok=True)
            elif tool=="technical_description":
                slug=row["params"]["output_folder"];parent=self.root/"outputs"/slug;parent.mkdir(exist_ok=True)
                output=parent/id
                self.run_qgis(row,{"roots":self.roots,"params":row["params"],"datasets":row["datasets"]},"technical_description",output)
                if not all((output/f).is_file() for f in ALLOWED_OUTPUTS):raise RuntimeError("Incomplete artifact set")
            elif tool=="application_prepare":
                from .application import run
                output=self.root/"outputs"/"applications"/id
                run(row["params"],output,lambda msg:self.store.log(id,msg))
                if not all((output/f).is_file() for f in APPLICATION_REQUIRED):raise RuntimeError("Incomplete draft application package")
            elif tool=="career_search":
                from .career import run
                output=self.root/"outputs"/"career"/id
                report=run(row["params"],output,lambda msg:self.store.log(id,msg))
                if report["mode"] in ("boards","jobspy"):
                    fresh=self.store.mark_career_seen([j["id"] for j in report["jobs"] if j["eligible_for_shortlist"]])
                    report["counts"]["new_matches"]=len(fresh)
                    for j in report["jobs"]:j["is_new_match"]=j["id"] in fresh
                    (output/"career-results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
                    self.store.log(id,f"{len(fresh)} new matching listings in this workspace.")
                    if row["repeat_seconds"] and not fresh:notify_completion=False
                if not all((output/f).is_file() for f in CAREER_OUTPUTS):raise RuntimeError("Incomplete career artifact set")
            elif tool=="reminder":self.store.log(id,"Reminder: "+row["params"]["message"])
            else:raise ValueError("Unapproved runnable tool")
            self.store.finish(id,"completed",output=str(output.relative_to(self.root)) if output else None)
            if notify_completion:self.notify(id,"completed")
        except Exception as exc:
            self.store.finish(id,"failed",str(exc)[:500],str(output.relative_to(self.root)) if output and output.exists() else None)
            self.notify(id,"failed")
    def notify(self,id,status):
        # Configuration remains outside repo and is created by the local owner.
        # Send generic status only, never filenames, locations or dataset values.
        config=self.root/"notifications.json"
        if not config.exists():return
        try:
            c=json.loads(config.read_text());message=f"Personal agent task {id[:8]} {status}. Open your private dashboard."
            if c.get("telegram",{}).get("enabled") is True:
                t=c["telegram"]
                if not isinstance(t.get("bot_token"),str) or not isinstance(t.get("chat_id"),str):raise ValueError("Missing authorized Telegram config")
                import re
                if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+",t["bot_token"]):raise ValueError("Invalid Telegram token")
                body=json.dumps({"chat_id":t["chat_id"],"text":message}).encode()
                req=urllib.request.Request("https://api.telegram.org/bot"+t["bot_token"]+"/sendMessage",data=body,headers={"Content-Type":"application/json"})
                with urllib.request.urlopen(req,timeout=10) as response:
                    if not json.loads(response.read()).get("ok"):raise ValueError("Telegram rejected request")
            if c.get("email",{}).get("enabled") is True:
                e=c["email"];m=EmailMessage();m["From"]=e["from"];m["To"]=e["to"];m["Subject"]="Personal agent status";m.set_content(message)
                with smtplib.SMTP_SSL(e["host"],int(e.get("port",465)),timeout=10,context=ssl.create_default_context()) as smtp:
                    smtp.login(e["username"],e["password"]);smtp.send_message(m)
            self.store.log(id,"Configured notification attempted successfully")
        except Exception:self.store.log(id,"Notification failed (credentials and details intentionally omitted)")
    def outputs(self,id):
        r=self.store.get(id)
        if not r or r["status"]!="completed" or not r["output_dir"]:return []
        path=(self.root/r["output_dir"]).resolve()
        if not path.is_relative_to((self.root/"outputs").resolve()):return []
        return sorted(f for f in (CAREER_OUTPUTS if r["tool"]=="career_search" else APPLICATION_OUTPUTS if r["tool"]=="application_prepare" else ALLOWED_OUTPUTS if r["tool"]=="technical_description" else set()) if (path/f).is_file() and not (path/f).is_symlink())
    def career_report(self,id):
        r=self.store.get(id)
        if not r or r["tool"]!="career_search":raise ValueError("Career task not found")
        return json.loads(self.file(id,"career-results.json").read_text(encoding="utf-8"))
    def application_report(self,id):
        r=self.store.get(id)
        if not r or r["tool"]!="application_prepare":raise ValueError("Preparation task not found")
        report=json.loads(self.file(id,"application-preview.json").read_text(encoding="utf-8"))
        return {**report,"digest":application_digest(self.file(id,"application-package.zip")),"review":self.store.application_review(id)}
    def file(self,id,name):
        if name not in self.outputs(id):raise ValueError("Output not available")
        path=(self.root/self.store.get(id)["output_dir"]/name).resolve()
        if not path.is_relative_to((self.root/"outputs").resolve()):raise ValueError("Invalid output location")
        return path
