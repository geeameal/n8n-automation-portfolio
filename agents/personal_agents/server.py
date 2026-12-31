"""Authenticated loopback dashboard, deliberately without a general shell endpoint."""
import argparse, hmac, html, json, mimetypes, os, secrets, socketserver, sys, time, threading
from pathlib import Path
from urllib.parse import urlsplit, unquote
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from http.cookies import SimpleCookie
from .coordinator import Coordinator
from .registry import interpret,TOOLS,clean_text

WEB=Path(__file__).with_name("web")
class WorkspaceLock:
    def __init__(self,root):
        self.f=(root/"instance.lock").open("a+b")
        if self.f.seek(0,os.SEEK_END)==0:self.f.write(b"1");self.f.flush()
        self.f.seek(0)
        try:
            if os.name=="nt":
                import msvcrt;msvcrt.locking(self.f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl;fcntl.flock(self.f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:self.f.close();raise RuntimeError("Workspace already has a running coordinator") from None
    def close(self):self.f.close()

def secure_write(path,data):
    if path.exists():raise ValueError("Refusing to overwrite existing private settings")
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    with os.fdopen(fd,"w",encoding="utf-8") as f:json.dump(data,f,indent=2)
def initialize(root,workspace,roots,demo=False,external=False,host=None,model=None,port=None):
    import shutil
    root.mkdir(parents=True,exist_ok=True)
    if (root/"settings.json").exists():raise ValueError("Workspace already initialized; settings preserved")
    if workspace not in ("personal","office"):raise ValueError("Choose personal or office workspace")
    roots=[str(Path(p).resolve(strict=True)) for p in roots]
    if any(not Path(r).is_dir() for r in roots):raise ValueError("Catalog roots must be directories")
    # Standard installations use sibling personal/office state directories. Prevent
    # accidental overlap with an existing sibling's authorized catalog or state.
    other=root.parent/("office" if workspace=="personal" else "personal")
    others=[other.resolve(),root.resolve()]
    if (other/"settings.json").is_file():
        others+=list(map(Path,json.loads((other/"settings.json").read_text())["catalog_roots"]))
    if any(Path(r).is_relative_to(o) or o.is_relative_to(Path(r)) for r in roots for o in others):
        raise ValueError("Authorized roots must not overlap either workspace state or the other workspace catalog")
    if demo:
        d=root/"synthetic-inputs";d.mkdir(exist_ok=True)
        for f in Path(__file__).resolve().parents[1].joinpath("examples").glob("*.geojson"):
            shutil.copyfile(f,d/f.name)
        roots.append(str(d.resolve()))
    if host:
        import re
        if not re.fullmatch(r"[A-Za-z0-9.-]+\.ts\.net(?::[0-9]{1,5})?",host):raise ValueError("Use the exact authorized Tailscale HTTPS hostname, optionally :port")
    if model:clean_text(model,"Ollama model",80)
    secure_write(root/"settings.json",{"workspace":workspace,"catalog_roots":roots,"external_scheduler":external,"allowed_tailnet_host":host,
        "ollama_model":model,"port":port or (8787 if workspace=="personal" else 8788)})
    secure_write(root/"access.json",{"login_key":secrets.token_urlsafe(32),"integration_token":secrets.token_urlsafe(32)})
    print("Workspace initialized. Access key is in "+str(root/"access.json")+" (do not share or upload).")

class App:
    def __init__(self,root,settings):
        self.root=root;self.settings=settings;self.secret=json.loads((root/"access.json").read_text());self.sessions={};self.attempts={};self.mu=threading.Lock()
        self.agent=Coordinator(root,settings["catalog_roots"],not settings.get("external_scheduler",False))
        self.agent.start()
    def command(self,command):
        tool,title=interpret(command)
        if self.settings.get("ollama_model") and tool=="todo":
            # No parameters, credentials, catalog paths or shell commands are sent.
            # This optional local router may only suggest one approved draft type.
            try:
                import urllib.request
                body=json.dumps({"model":self.settings["ollama_model"],"stream":False,"format":"json","options":{"num_predict":48},
                    "prompt":"Classify the text as technical_description, career_search, application_prepare, reminder, or todo. Return only JSON with key tool. Do not execute it. Text: "+title}).encode()
                with urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11434/api/generate",data=body,headers={"Content-Type":"application/json"}),timeout=8) as response:
                    guess=json.loads(json.loads(response.read())["response"]).get("tool")
                    if guess in ("technical_description","career_search","application_prepare","reminder","todo"):tool=guess
            except Exception:pass
        return self.agent.store.create(tool,title,draft=True)

class Handler(BaseHTTPRequestHandler):
    server_version="LocalAgent"
    def log_message(self,fmt,*args): pass  # no access tokens or URLs in logs
    @property
    def app(self):return self.server.app
    def send(self,status,body,typ="application/json; charset=utf-8",headers=None):
        if isinstance(body,dict) or isinstance(body,list):body=json.dumps(body,ensure_ascii=False).encode()
        elif isinstance(body,str):body=body.encode()
        self.send_response(status);self.send_header("Content-Type",typ);self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY");self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        if headers:
            for k,v in headers.items():self.send_header(k,v)
        self.end_headers();self.wfile.write(body)
    def host_ok(self):
        h=self.headers.get("Host","").lower();port=self.server.server_port
        allowed={f"127.0.0.1:{port}",f"localhost:{port}"}
        if self.app.settings.get("allowed_tailnet_host"):allowed.add(self.app.settings["allowed_tailnet_host"].lower())
        return h in allowed
    def session(self):
        c=SimpleCookie()
        try:c.load(self.headers.get("Cookie",""));sid=c["agent_session"].value
        except (KeyError,ValueError):return None
        with self.app.mu:
            s=self.app.sessions.get(sid)
            if s and s["expires"]>time.time():return s
        return None
    def api_body(self):
        if self.headers.get("Content-Type","").split(";")[0]!="application/json":raise ValueError("JSON request required")
        n=int(self.headers.get("Content-Length","0"))
        if n<2 or n>128000:raise ValueError("Invalid request size")
        b=json.loads(self.rfile.read(n))
        if not isinstance(b,dict):raise ValueError("Object expected")
        return b
    def integration(self):
        a=self.headers.get("Authorization","")
        return hmac.compare_digest(a,"Bearer "+self.app.secret["integration_token"])
    def csrf(self,s):
        return s and hmac.compare_digest(self.headers.get("X-CSRF-Token",""),s["csrf"])
    def do_GET(self):
        if not self.host_ok():return self.send(403,{"error":"Unapproved host"})
        path=urlsplit(self.path).path
        if path in ("/","/index.html","/app.js","/style.css"):
            f=WEB/("index.html" if path=="/" else path[1:])
            return self.send(200,f.read_bytes(),{"html":"text/html; charset=utf-8","js":"application/javascript; charset=utf-8","css":"text/css; charset=utf-8"}[f.suffix[1:]])
        if path=="/api/session":
            s=self.session();return self.send(200,{"authenticated":bool(s),"csrf":s["csrf"] if s else None,"workspace":self.app.settings["workspace"]})
        if not self.session():return self.send(401,{"error":"Sign in"})
        try:
            st=self.app.agent.store
            if path=="/api/tasks":
                rows=st.list()
                # Display catalog names, not raw dataset paths/credential settings.
                for r in rows:r["outputs"]=self.app.agent.outputs(r["id"]);r.pop("datasets",None);r.pop("output_dir",None)
                return self.send(200,rows)
            if path=="/api/catalog":
                return self.send(200,list(st.catalog().values()))
            if path=="/api/events":return self.send(200,st.events())
            if path=="/api/career/applications":return self.send(200,st.career_applications())
            if path=="/api/career/sources":
                from .career import source_catalog
                return self.send(200,source_catalog())
            if path.startswith("/api/application/results/"):
                return self.send(200,self.app.agent.application_report(path.rsplit("/",1)[-1]))
            if path.startswith("/api/career/results/"):
                return self.send(200,self.app.agent.career_report(path.rsplit("/",1)[-1]))
            parts=path.split("/")
            if len(parts)==5 and parts[1:3]==["api","tasks"] and parts[4]=="logs":return self.send(200,st.logs(parts[3]))
            if len(parts)==5 and parts[1:3]==["api","files"]:
                name=unquote(parts[4]);f=self.app.agent.file(parts[3],name)
                self.send_response(200);self.send_header("Content-Type",mimetypes.guess_type(name)[0] or "application/octet-stream")
                self.send_header("Content-Disposition",'attachment; filename="'+name+'"');self.send_header("Content-Length",str(f.stat().st_size))
                self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.end_headers()
                with f.open("rb") as fp:
                    import shutil;shutil.copyfileobj(fp,self.wfile)
                return
            return self.send(404,{"error":"Not found"})
        except (ValueError,OSError):return self.send(404,{"error":"Requested output not available"})
    def do_POST(self):
        if not self.host_ok():return self.send(403,{"error":"Unapproved host"})
        path=urlsplit(self.path).path
        try:
            body=self.api_body()
            if path=="/api/login":
                ip=self.client_address[0]
                with self.app.mu:
                    attempts=[x for x in self.app.attempts.get(ip,[]) if x>time.time()-60]
                    if len(attempts)>=10:return self.send(429,{"error":"Too many attempts; wait one minute"})
                    attempts.append(time.time());self.app.attempts[ip]=attempts
                    key=body.get("key")
                    if not isinstance(key,str) or not hmac.compare_digest(key,self.app.secret["login_key"]):return self.send(401,{"error":"Invalid access key"})
                    sid=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(32)
                    self.app.sessions={k:v for k,v in self.app.sessions.items() if v["expires"]>time.time()}
                    self.app.sessions[sid]={"csrf":csrf,"expires":time.time()+43200}
                secure="; Secure" if self.headers.get("Host","").lower()==str(self.app.settings.get("allowed_tailnet_host","")).lower() else ""
                return self.send(200,{"csrf":csrf},"application/json",{"Set-Cookie":f"agent_session={sid}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200{secure}"})
            if path=="/api/tick":
                if not self.integration() and not self.csrf(self.session()):return self.send(403,{"error":"Unauthorized scheduler"})
                self.app.agent.tick();return self.send(200,{"accepted":True})
            session=self.session()
            if not self.csrf(session):return self.send(403,{"error":"Authentication and CSRF token required"})
            st=self.app.agent.store
            if path=="/api/logout":
                with self.app.mu:
                    for sid,s in list(self.app.sessions.items()):
                        if s is session:del self.app.sessions[sid]
                return self.send(200,{"ok":True},headers={"Set-Cookie":"agent_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0"})
            if path=="/api/command":id=self.app.command(body.get("command"))
            elif path=="/api/catalog/scan":id=st.create("catalog_scan","Refresh authorized dataset catalog",{})
            elif path=="/api/career/track":
                if body.get("confirmed") is not True:raise ValueError("Confirm manual application stage; no application is submitted")
                report=self.app.agent.career_report(body.get("task_id"))
                job=next((j for j in report["jobs"] if j["id"]==body.get("job_id")),None)
                if not job or not job["eligible_for_shortlist"]:raise ValueError("Choose a reviewable listing from an actual completed search")
                id=st.track_career(body["task_id"],job,body.get("status"),body.get("notes",""),report["mode"]=="demo")
            elif path in ("/api/application/approve","/api/application/record-submission"):
                if body.get("confirmed") is not True:raise ValueError("Explicit confirmation required")
                id=body.get("task_id");report=self.app.agent.application_report(id)
                if body.get("digest")!=report["digest"]:raise ValueError("Package changed; review the current version")
                if path.endswith("/approve"):st.approve_application(id,report["digest"])
                else:
                    if report["synthetic"]:raise ValueError("Synthetic example cannot be recorded as a real submission")
                    st.record_application_submission(id,report["digest"],body.get("note"))
            elif path=="/api/career/remind":
                if body.get("confirmed") is not True:raise ValueError("Confirm the reminder time")
                id=st.career_reminder(body.get("application_id"),body.get("due"))
            elif path=="/api/tasks":
                id=st.create(body.get("tool"),body.get("title"),body.get("params"),body.get("priority",2),body.get("deadline"),body.get("due"),body.get("repeat_seconds"))
            else:
                parts=path.split("/")
                if len(parts)!=5 or parts[1:3]!=["api","tasks"]:return self.send(404,{"error":"Not found"})
                id=parts[3];action=parts[4]
                if action=="submit":st.submit(id,body.get("params"),body.get("priority",2),body.get("deadline"),body.get("due"),body.get("repeat_seconds"))
                elif action=="complete":st.complete_todo(id)
                elif action=="retry":id=st.retry(id)
                elif action=="stop-repeat":st.stop_recurrence(id)
                else:return self.send(404,{"error":"Unknown action"})
            if self.app.agent.embedded_scheduler:self.app.agent.tick()
            return self.send(200,{"id":id})
        except (ValueError,TypeError,KeyError,OverflowError) as e:return self.send(400,{"error":str(e)[:350]})
        except Exception:return self.send(500,{"error":"Local operation failed; check server/task logs"})

def main():
    p=argparse.ArgumentParser();p.add_argument("action",choices=["init","serve","show-access","check-stopped"]);p.add_argument("--root",required=True,type=Path)
    p.add_argument("--workspace",choices=["personal","office"],default="personal");p.add_argument("--catalog-root",action="append",default=[])
    p.add_argument("--demo",action="store_true");p.add_argument("--external-scheduler",action="store_true");p.add_argument("--tailnet-host");p.add_argument("--ollama-model");p.add_argument("--port",type=int)
    a=p.parse_args();root=a.root.resolve()
    if a.action=="init":initialize(root,a.workspace,a.catalog_root,a.demo,a.external_scheduler,a.tailnet_host,a.ollama_model,a.port);return
    if a.action=="show-access":print((root/"access.json").read_text());return
    if a.action=="check-stopped":
        try:lock=WorkspaceLock(root)
        except RuntimeError:sys.exit(1)
        lock.close();return
    settings=json.loads((root/"settings.json").read_text());lock=WorkspaceLock(root)
    try:
        # A stale stop marker after abrupt reboot must not cancel the recovered service.
        (root/"stop.request").unlink(missing_ok=True)
        server=ThreadingHTTPServer(("127.0.0.1",int(settings["port"])),Handler)
        server.app=App(root,settings)
        print(f"Private {settings['workspace']} dashboard at http://127.0.0.1:{settings['port']}",flush=True)
        marker=root/"stop.request"
        def monitor():
            while not server.app.agent.stopping.wait(1):
                if marker.exists():
                    server.app.agent.stop();server.shutdown();break
        threading.Thread(target=monitor,daemon=True).start()
        try:server.serve_forever()
        finally:
            server.app.agent.stop();server.server_close()
            if server.app.agent.thread:server.app.agent.thread.join()
            marker.unlink(missing_ok=True)
    finally:lock.close()
if __name__=="__main__":main()
