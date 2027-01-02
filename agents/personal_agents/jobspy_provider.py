"""Optional, isolated JobSpy 1.5.1 adapter. Only public search inputs leave the desk."""
import contextlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

VERSION = "1.5.1"
SITES = ("indeed", "seek", "linkedin")
COUNTRIES = ("Philippines", "Australia")
JOB_TYPES = ("any", "fulltime", "parttime", "contract", "temporary")

def validate_query(q):
    if not isinstance(q, dict):
        raise ValueError("Choose one JobSpy source and a public search query")
    site, country = q.get("site"), q.get("country")
    if site not in SITES or country not in COUNTRIES:
        raise ValueError("Choose Indeed, SEEK/JobStreet or LinkedIn; Philippines or Australia")
    def phrase(key, optional=False):
        s = q.get(key, "")
        if not isinstance(s, str) or len(s) > 80 or any(ord(c) < 32 for c in s):
            raise ValueError("Enter a short public search phrase, not personal information")
        s = s.strip()
        if (not optional and len(s) < 2) or (s and not re.fullmatch(r"[\w .,+&'()/\-]+", s)):
            raise ValueError("Invalid public search phrase")
        return s
    term, location = phrase("term"), phrase("location", True)
    remote = q.get("remote", False)
    limit, hours = q.get("limit", 15), q.get("hours", 168)
    kind = q.get("job_type", "any")
    if type(remote) is not bool or type(limit) is not int or limit not in (10,15,20) or type(hours) is not int or hours not in (24,72,168) or kind not in JOB_TYPES:
        raise ValueError("Invalid search filters or result limit")
    return {"site":site,"country":country,"term":term,"location":location,"remote":remote,
            "limit":limit,"hours":hours,"job_type":kind}

def clean(v, limit):
    if not isinstance(v, str):
        return ""
    return "".join(c for c in v if ord(c) >= 32 or c in "\n\t\r").strip()[:limit]

def salary_number(v):
    if isinstance(v, (int,float)) and not isinstance(v,bool) and math.isfinite(v) and v >= 0:
        return float(v)
    return None

def normalize_result(frame, q):
    """Serialize only selected fields, never dataframe NaNs or contact details."""
    attrs = frame.attrs
    if attrs.get("errors"):
        # Do not silently turn blocked/failed boards into no vacancies or retry them.
        raise RuntimeError("JobSpy source failed or was blocked")
    warn = bool(attrs.get("warnings"))
    rows = []
    for item in frame.head(q["limit"]).to_dict("records"):
        posted = item.get("date_posted")
        if hasattr(posted,"isoformat"):
            try: posted=posted.isoformat()
            except (ValueError,TypeError): posted=""
        posted = clean(posted,10)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",posted): posted=""
        remote = item.get("is_remote")
        remote = remote if type(remote) is bool else None
        salary = {k:salary_number(item.get(k)) for k in ("min_amount","max_amount")}
        salary.update(currency=clean(item.get("currency"),10),interval=clean(item.get("interval"),20),
                      basis=clean(item.get("salary_source"),40))
        rows.append({"site":clean(item.get("site"),20),"title":clean(item.get("title"),180),
                     "company":clean(item.get("company"),180),"location":clean(item.get("location"),180),
                     "url":item["job_url"] if isinstance(item.get("job_url"),str) and len(item["job_url"])<=500 else "","description":clean(item.get("description"),18000),
                     "posted":posted,"remote":remote,"employment_type":clean(item.get("job_type"),60),
                     "salary":salary})
    return {"rows":rows,"received":len(frame),"warnings":warn}

def scrape_query(q, scrape):
    q=validate_query(q)
    kwargs={"site_name":[q["site"]],"search_term":q["term"],"country_indeed":q["country"],
            "results_wanted":q["limit"],"hours_old":q["hours"],"is_remote":q["remote"],
            "description_format":"plain","fetch_description":False,"verbose":0}
    # LinkedIn's location is worldwide; country-wide search needs an explicit country.
    if q["location"] or q["site"]=="linkedin":
        kwargs["location"]=q["location"] or q["country"]
    if q["job_type"]!="any":
        kwargs["job_type"]=q["job_type"]
    return normalize_result(scrape(**kwargs),q)

def interpreter():
    if os.name=="nt":
        root=Path(os.environ["LOCALAPPDATA"])/"PersonalAgentDesk"/"jobspy-venvs"/VERSION
        return root/"Scripts"/"python.exe"
    return Path.home()/".local"/"share"/"PersonalAgentDesk"/"jobspy-venvs"/VERSION/"bin"/"python"

def retrieve(q):
    q=validate_query(q)
    python=interpreter()
    if not python.is_file():
        raise ValueError("JobSpy is not installed. Run the optional Install-JobSpy.cmd first.")
    env={k:v for k,v in os.environ.items() if k.lower() not in
         ("http_proxy","https_proxy","all_proxy","no_proxy","pythonpath","pythonhome")}
    try:
        result=subprocess.run([str(python),"-I",str(Path(__file__).resolve()),"--worker"],
                              input=json.dumps(q),stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                              encoding="utf-8",errors="strict",timeout=120,env=env,check=False)
        if result.returncode!=0:
            raise ValueError("JobSpy source failed, was blocked, or is unavailable. Check the source and permission; no automatic retry.")
        if len(result.stdout)>2_000_000:
            raise ValueError("JobSpy response exceeded the local limit")
        data=json.loads(result.stdout)
        if not isinstance(data,dict) or not isinstance(data.get("rows"),list) or len(data["rows"])>q["limit"]:
            raise ValueError("Unexpected JobSpy response")
        return data
    except subprocess.TimeoutExpired:
        raise ValueError("JobSpy timed out; no automatic retry. Check source availability.") from None
    except (OSError,UnicodeError,json.JSONDecodeError):
        raise ValueError("JobSpy worker could not return a valid result; check the optional installation.") from None

def worker():
    # The subprocess receives only validated public search fields, never the CV or access keys.
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    q=validate_query(json.load(sys.stdin))
    with contextlib.redirect_stdout(sys.stderr):
        if importlib.metadata.version("python-jobspy")!=VERSION:
            raise RuntimeError("Unexpected installed JobSpy version")
        from jobspy import scrape_jobs
        data=scrape_query(q,scrape_jobs)
    print(json.dumps(data,ensure_ascii=False,allow_nan=False))

if __name__=="__main__":
    if sys.argv[1:]!=["--worker"]:
        raise SystemExit(2)
    try: worker()
    except Exception: raise SystemExit(1)
