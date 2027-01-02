"""SQLite job queue with atomic claim, persistent status/logs and recurring due dates."""
import sqlite3,json,uuid,threading
from contextlib import contextmanager
from pathlib import Path
from datetime import datetime,timedelta,timezone
from .registry import now,utc_time,clean_text,validate

class Store:
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.path=self.root/"tasks.sqlite3"
        with self.connect() as c:
            c.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY,tool TEXT,title TEXT,status TEXT,priority INTEGER,deadline TEXT,due TEXT,repeat_seconds INTEGER,params TEXT,datasets TEXT,created TEXT,updated TEXT,error TEXT,parent_id TEXT,output_dir TEXT, UNIQUE(parent_id,due));
            CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY,task_id TEXT,at TEXT,message TEXT);
            CREATE TABLE IF NOT EXISTS catalog(id TEXT PRIMARY KEY,entry TEXT);
            CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,task_id TEXT,at TEXT,message TEXT,notification_status TEXT);
            CREATE TABLE IF NOT EXISTS deadline_notices(task_id TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS career_applications(id TEXT PRIMARY KEY,task_id TEXT NOT NULL,job TEXT NOT NULL,status TEXT NOT NULL,notes TEXT NOT NULL,updated TEXT NOT NULL,synthetic INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS career_history(id INTEGER PRIMARY KEY,application_id TEXT NOT NULL,status TEXT NOT NULL,at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS application_reviews(task_id TEXT PRIMARY KEY,digest TEXT NOT NULL,approved TEXT NOT NULL,submitted TEXT,submission_note TEXT);
            CREATE TABLE IF NOT EXISTS career_seen(job_id TEXT PRIMARY KEY,first_seen TEXT NOT NULL,last_seen TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS career_reminders(application_id TEXT NOT NULL,due TEXT NOT NULL,task_id TEXT NOT NULL,UNIQUE(application_id,due));
            """)
    @contextmanager
    def connect(self):
        c=sqlite3.connect(self.path,timeout=15);c.row_factory=sqlite3.Row
        try:
            with c:yield c
        finally:c.close()
    def catalog(self):
        with self.connect() as c:return {r["id"]:json.loads(r["entry"]) for r in c.execute("SELECT * FROM catalog")}
    def replace_catalog(self,entries):
        with self.connect() as c:
            c.execute("DELETE FROM catalog");c.executemany("INSERT INTO catalog VALUES (?,?)",[(r["id"],json.dumps(r)) for r in entries])
    def log(self,id,message):
        with self.connect() as c:c.execute("INSERT INTO logs(task_id,at,message) VALUES (?,?,?)",(id,now(),str(message)[:1500]))
    def event(self,id,message):
        with self.connect() as c:c.execute("INSERT INTO events(task_id,at,message,notification_status) VALUES (?,?,?,'local')",(id,now(),message[:500]))
    def events(self):
        with self.connect() as c:return [dict(r) for r in c.execute("SELECT * FROM events ORDER BY id DESC LIMIT 100")]
    @staticmethod
    def decode(r):
        if r is None:return None
        d=dict(r);d["params"]=json.loads(d["params"]);d["datasets"]=json.loads(d["datasets"]);return d
    def get(self,id):
        with self.connect() as c:return self.decode(c.execute("SELECT * FROM tasks WHERE id=?",(id,)).fetchone())
    def list(self):
        with self.connect() as c:return [self.decode(r) for r in c.execute("SELECT * FROM tasks ORDER BY created DESC,rowid DESC LIMIT 250")]
    def logs(self,id):
        with self.connect() as c:return [dict(r) for r in c.execute("SELECT at,message FROM logs WHERE task_id=? ORDER BY id",(id,))]
    def create(self,tool,title,params=None,priority=2,deadline=None,due=None,repeat_seconds=None,draft=False,parent_id=None):
        from .registry import TOOLS
        if tool not in TOOLS: raise ValueError("Unapproved tool")
        title=clean_text(title,"Task title",500)
        if not isinstance(priority,int) or isinstance(priority,bool) or not 1<=priority<=3: raise ValueError("Priority must be 1–3")
        due=utc_time(due) or now(); deadline=utc_time(deadline)
        if repeat_seconds in (None,0): repeat_seconds=None
        elif not isinstance(repeat_seconds,int) or isinstance(repeat_seconds,bool) or not 60<=repeat_seconds<=31536000: raise ValueError("Recurrence must be 60 seconds to one year")
        if draft and tool not in ("technical_description","career_search","application_prepare","reminder","todo"): raise ValueError("Tool cannot be drafted")
        p,ds=({}, {}) if draft else validate(tool,params or {},self.catalog())
        if repeat_seconds and not (tool=="reminder" or (tool=="career_search" and not draft and p.get("mode") in ("boards","jobspy") and repeat_seconds>=86400)):
            raise ValueError("Repeated career search requires authorized live sources and at least 24 hours")
        state="awaiting_input" if draft or tool=="todo" else "queued"
        id=uuid.uuid4().hex; stamp=now()
        with self.connect() as c:
            c.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(id,tool,title,state,priority,deadline,due,repeat_seconds,json.dumps(p),json.dumps(ds),stamp,stamp,None,parent_id,None))
        self.log(id,"Awaiting confirmed inputs" if state=="awaiting_input" else "Queued")
        return id
    def submit(self,id,params,priority=2,deadline=None,due=None,repeat_seconds=None):
        old=self.get(id)
        if not old or old["status"]!="awaiting_input": raise ValueError("Task is not awaiting input")
        if not isinstance(priority,int) or isinstance(priority,bool) or not 1<=priority<=3: raise ValueError("Invalid priority")
        due=utc_time(due) or now();deadline=utc_time(deadline)
        if repeat_seconds not in (None,0) and (not isinstance(repeat_seconds,int) or isinstance(repeat_seconds,bool) or not 60<=repeat_seconds<=31536000): raise ValueError("Invalid recurrence")
        p,ds=validate(old["tool"],params,self.catalog())
        if repeat_seconds and not (old["tool"]=="reminder" or (old["tool"]=="career_search" and p.get("mode") in ("boards","jobspy") and repeat_seconds>=86400)):
            raise ValueError("Repeated career search requires authorized live sources and at least 24 hours")
        state="awaiting_input" if old["tool"]=="todo" else "queued"
        with self.connect() as c:
            n=c.execute("UPDATE tasks SET params=?,datasets=?,status=?,priority=?,deadline=?,due=?,repeat_seconds=?,updated=? WHERE id=? AND status='awaiting_input'",(json.dumps(p),json.dumps(ds),state,priority,deadline,due,repeat_seconds or None,now(),id)).rowcount
            if not n: raise ValueError("Task changed; refresh")
        self.log(id,"Inputs confirmed")
    def recover(self):
        with self.connect() as c:
            rows=c.execute("SELECT id FROM tasks WHERE status='running'").fetchall()
            c.execute("UPDATE tasks SET status='failed',error='Interrupted by service restart; inspect partial files and retry explicitly.',updated=? WHERE status='running'",(now(),))
        for r in rows:self.log(r["id"],"Interrupted; not automatically re-executed")
    def overdue(self):
        with self.connect() as c:
            rows=c.execute("SELECT id,title FROM tasks WHERE deadline IS NOT NULL AND deadline<=? AND status IN ('queued','running','awaiting_input') AND id NOT IN (SELECT task_id FROM deadline_notices)",(now(),)).fetchall()
            for r in rows:
                c.execute("INSERT OR IGNORE INTO deadline_notices VALUES (?)",(r["id"],))
                c.execute("INSERT INTO events(task_id,at,message,notification_status) VALUES (?,?,?,'local')",(r["id"],now(),"Deadline reached: "+r["title"]))
        return [r["id"] for r in rows]
    def claim(self):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM tasks WHERE status='queued' AND due<=? ORDER BY priority ASC, COALESCE(deadline,'9999'),due,created LIMIT 1",(now(),)).fetchone()
            if not row:return None
            c.execute("UPDATE tasks SET status='running',updated=? WHERE id=?",(now(),row["id"]))
        self.log(row["id"],"Running approved tool");return self.get(row["id"])
    def finish(self,id,state,error=None,output=None):
        if state not in ("completed","failed"): raise ValueError("Invalid finish state")
        with self.connect() as c:
            row=c.execute("SELECT * FROM tasks WHERE id=? AND status='running'",(id,)).fetchone()
            if not row: raise ValueError("Task not running")
            c.execute("UPDATE tasks SET status=?,updated=?,error=?,output_dir=? WHERE id=?",(state,now(),error,output,id))
            if state=="completed" and row["repeat_seconds"]:
                period=timedelta(seconds=row["repeat_seconds"]);due=datetime.fromisoformat(row["due"])+period; current=datetime.now(timezone.utc)
                if due<=current: due+=period*(int((current-due)/period)+1)
                c.execute("INSERT OR IGNORE INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(uuid.uuid4().hex,row["tool"],row["title"],"queued",row["priority"],None,due.isoformat(timespec="seconds"),row["repeat_seconds"],row["params"],row["datasets"],now(),now(),None,id,None))
        self.log(id,state+(": "+error if error else ""));self.event(id,state+": "+row["title"])
    def complete_todo(self,id):
        with self.connect() as c:
            n=c.execute("UPDATE tasks SET status='completed',updated=? WHERE id=? AND status='awaiting_input' AND tool='todo'",(now(),id)).rowcount
            if not n: raise ValueError("Only open secretary to-dos may be completed manually")
        self.log(id,"Marked complete by user");self.event(id,"To-do completed")
    def retry(self,id):
        old=self.get(id)
        if not old or old["status"]!="failed": raise ValueError("Only failed tasks may be retried")
        # Re-confirm technical inputs; cannot silently use stale dataset snapshots.
        return self.create(old["tool"],old["title"],old["params"],old["priority"],old["deadline"],draft=old["tool"] in ("technical_description","career_search","application_prepare"),parent_id=id)

    def career_applications(self):
        with self.connect() as c:
            return [{**dict(r),"job":json.loads(r["job"]),"history":[dict(h) for h in c.execute("SELECT status,at FROM career_history WHERE application_id=? ORDER BY id",(r["id"],))],"reminders":[dict(t) for t in c.execute("SELECT due,task_id FROM career_reminders WHERE application_id=? ORDER BY due",(r["id"],))]} for r in c.execute("SELECT * FROM career_applications ORDER BY updated DESC LIMIT 500")]
    def track_career(self,task_id,job,status,notes="",synthetic=False):
        from .career import STATUSES
        if status not in STATUSES:raise ValueError("Invalid application stage")
        if notes:notes=clean_text(notes,"Application notes",500)
        else:notes=""
        identity=job["id"]
        summary={k:job[k] for k in ("id","title","company","location","url","deadline","source","score","sponsorship")}
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            prev=c.execute("SELECT status,synthetic FROM career_applications WHERE id=?",(identity,)).fetchone()
            if prev and bool(prev["synthetic"])!=bool(synthetic):raise ValueError("Synthetic and real applications must remain separate")
            if not prev and status!="shortlisted":raise ValueError("Shortlist the job before tracking later stages")
            c.execute("INSERT INTO career_applications VALUES (?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET task_id=excluded.task_id,job=excluded.job,status=excluded.status,notes=excluded.notes,updated=excluded.updated",(identity,task_id,json.dumps(summary),status,notes,now(),int(synthetic)))
            if not prev or prev["status"]!=status:c.execute("INSERT INTO career_history(application_id,status,at) VALUES (?,?,?)",(identity,status,now()))
        return identity
    def career_reminder(self,id,due):
        stamp=utc_time(due)
        if not stamp or stamp<=now():raise ValueError("Choose a future reminder time")
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            a=c.execute("SELECT * FROM career_applications WHERE id=?",(id,)).fetchone()
            if not a:raise ValueError("Shortlist the application first")
            old=c.execute("SELECT task_id FROM career_reminders WHERE application_id=? AND due=?",(id,stamp)).fetchone()
            if old:return old["task_id"]
            job=json.loads(a["job"]);title=("Synthetic reminder: " if a["synthetic"] else "Career follow-up: ")+job["title"]+" — "+job["company"]
            task=uuid.uuid4().hex;created=now()
            c.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(task,"reminder",title,"queued",2,None,stamp,None,json.dumps({"message":title}),"{}",created,created,None,None,None))
            c.execute("INSERT INTO career_reminders VALUES (?,?,?)",(id,stamp,task))
            c.execute("INSERT INTO logs(task_id,at,message) VALUES (?,?,?)",(task,created,"Application reminder explicitly scheduled"))
            return task

    def stop_recurrence(self,id):
        """Cancel the selected repeating search's next run; active work may finish."""
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM tasks WHERE id=? AND tool='career_search' AND repeat_seconds IS NOT NULL",(id,)).fetchone()
            if not row or row["status"] not in ("queued","running"):raise ValueError("Select the active or next repeating career search")
            state="cancelled" if row["status"]=="queued" else "running"
            c.execute("UPDATE tasks SET repeat_seconds=NULL,status=?,updated=? WHERE id=?",(state,now(),id))
        self.log(id,"User stopped recurring career search; an active run may finish")
    def mark_career_seen(self,ids):
        fresh=[];stamp=now()
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            for id in dict.fromkeys(ids):
                exists=c.execute("SELECT 1 FROM career_seen WHERE job_id=?",(id,)).fetchone()
                if not exists:fresh.append(id)
                c.execute("INSERT INTO career_seen VALUES (?,?,?) ON CONFLICT(job_id) DO UPDATE SET last_seen=excluded.last_seen",(id,stamp,stamp))
        return fresh

    def application_review(self,id):
        with self.connect() as c:
            row=c.execute("SELECT * FROM application_reviews WHERE task_id=?",(id,)).fetchone()
            return dict(row) if row else None

    def approve_application(self,id,digest):
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT tool,status FROM tasks WHERE id=?",(id,)).fetchone()
            if not row or row["tool"]!="application_prepare" or row["status"]!="completed":raise ValueError("Select a completed preparation task")
            old=c.execute("SELECT * FROM application_reviews WHERE task_id=?",(id,)).fetchone()
            if old and old["submitted"]:raise ValueError("Already recorded as manually submitted; prepare a new version")
            c.execute("INSERT INTO application_reviews VALUES (?,?,?,NULL,NULL) ON CONFLICT(task_id) DO UPDATE SET digest=excluded.digest,approved=excluded.approved",(id,digest,now()))
        self.log(id,"User approved exact draft package version; no submission performed")
        return self.application_review(id)

    def record_application_submission(self,id,digest,note):
        note=clean_text(note,"Manual submission reference / note",500)
        with self.connect() as c:
            c.execute("BEGIN IMMEDIATE")
            row=c.execute("SELECT * FROM application_reviews WHERE task_id=?",(id,)).fetchone()
            if not row or row["digest"]!=digest:raise ValueError("Review and approve the current package version first")
            if row["submitted"]:raise ValueError("Submission already recorded")
            c.execute("UPDATE application_reviews SET submitted=?,submission_note=? WHERE task_id=?",(now(),note,id))
        self.log(id,"User recorded actual manual submission; the tool did not send it")
        return self.application_review(id)
