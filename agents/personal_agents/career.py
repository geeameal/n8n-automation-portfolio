"""Career screening, evidence-based application drafts and approved public feeds.
No application submission, arbitrary URL retrieval, LLM, or external candidate upload.
"""
import csv
import hashlib
import html
import json
import re
import urllib.request
from datetime import date, timedelta
from html.parser import HTMLParser
from urllib.parse import urlsplit
from pathlib import Path

SKILLS=("GIS","QGIS","PyQGIS","ArcGIS","Python","Google Earth Engine","JavaScript","SQL",
        "PostGIS","KoboToolbox","Looker Studio","WebGIS","n8n","API","automation","data analysis",
        "remote sensing","spatial analysis","project monitoring","environmental safeguards",
        "electronics","robotics","IoT","AutoCAD","civil engineering","surveying","Excel",
        "Power BI","AWS","Docker","Kubernetes","financial analysis","project management")
STATUSES=("shortlisted","draft_reviewed","applied_manually","interview","offer","rejected","withdrawn")
OUTPUTS={"career-results.json","career-shortlist.csv","application-briefs.md"}
MAX_JOBS=150
MAX_BOARDS=6

def source_catalog():
    return json.loads(Path(__file__).with_name("career-sources.json").read_text(encoding="utf-8"))

def risk_flags(description,source="manual"):
    patterns=[(r"\b(?:processing fee|registration fee|placement fee|pay upfront|advance payment|deposit required|training fee)\b","Fee/payment requested — verify employer independently"),(r"\b(?:guaranteed (?:job|visa|placement)|guaranteed sponsorship)\b","Guaranteed employment/visa claim — independently verify"),(r"\b(?:password|one.time password|OTP|bank account details|credit card details)\b","Sensitive information mentioned — do not share before legitimacy is verified")]
    flags=[label for pattern,label in patterns if re.search(pattern,description,re.I)]
    if source.startswith("facebook"):flags.insert(0,"Facebook lead — cross-check an official employer posting before applying")
    if source=="manual":flags.insert(0,"User-supplied listing — check original employer source")
    if source.startswith("jobspy:"):flags.insert(0,"Third-party search lead — confirm availability, salary and requirements on the employer site")
    return flags

def text(v,label,n=180,optional=False):
    if optional and v in (None,""):return ""
    if not isinstance(v,str) or not v.strip() or len(v)>n or any(ord(c)<32 and c not in "\n\t\r" for c in v):
        raise ValueError(f"{label} must be text (max {n} characters)")
    return v.strip()

def strings(v,label,limit=40,n=120):
    if not isinstance(v,list) or len(v)>limit:raise ValueError(f"{label}: enter at most {limit} items")
    result=[]
    for item in v:
        s=text(item,label,n)
        if s.casefold() not in {x.casefold() for x in result}:result.append(s)
    return result

def url(v):
    if not v:return ""
    v=text(v,"Source link",500)
    try:p=urlsplit(v)
    except ValueError:raise ValueError("Use a valid HTTPS source link") from None
    if p.scheme!="https" or not p.hostname or p.username or p.password or any(c.isspace() or ord(c)<32 for c in v):raise ValueError("Use a valid HTTPS source link without credentials")
    return v

def deadline(v):
    if not v:return ""
    if not isinstance(v,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",v):raise ValueError("Deadline must be YYYY-MM-DD or blank")
    try:return date.fromisoformat(v).isoformat()
    except ValueError:raise ValueError("Invalid deadline") from None

def profile(p):
    if not isinstance(p,dict):raise ValueError("Candidate profile is required")
    skills=strings(p.get("skills",[]),"Candidate skill")
    if not skills:raise ValueError("Enter at least one verified skill")
    roles=strings(p.get("roles",[]),"Target role",12)
    regions=strings(p.get("regions",[]),"Target location",12)
    if not roles or not regions:raise ValueError("Enter target roles and locations")
    return {"name":text(p.get("name"),"Candidate / preferred name",120),"skills":skills,
            "facts":strings(p.get("facts",[]),"Verified evidence example",15,500),"roles":roles,"regions":regions}

def job(j,source="manual",skill_basis="user-entered requirements"):
    if not isinstance(j,dict):raise ValueError("Job must be an object")
    title=text(j.get("title"),"Job title");company=text(j.get("company"),"Employer")
    location=text(j.get("location"),"Location",180,True) or "Not stated"
    link=url(j.get("url"))
    desc=text(j.get("description"),"Job listing description / sponsorship evidence",18000,True)
    skills=strings(j.get("skills",[]),"Job skill")
    if j.get("skill_basis")=="detected keywords; not verified requirements":skill_basis=j["skill_basis"]
    closing=deadline(j.get("deadline"))
    if source=="manual" and not link:raise ValueError("Manual listings require the original HTTPS source link")
    if source=="manual" and urlsplit(link).hostname in ("facebook.com","www.facebook.com","m.facebook.com","fb.com","www.fb.com","fb.watch","www.fb.watch"):
        source="facebook:manual"
    if not skills and source in ("manual","facebook:manual") and desc:
        skills=detected_skills(desc+" "+title)
        skill_basis="detected keywords; not verified requirements"
    if source=="synthetic":
        identity=(source+"|"+(link or (company+"|"+title+"|"+location))).casefold()
    else:
        parsed=urlsplit(link)
        identity="real|"+parsed.scheme.lower()+"://"+parsed.netloc.lower()+parsed.path+("?"+parsed.query if parsed.query else "")
    return {"id":hashlib.sha256(identity.encode()).hexdigest()[:24],"source":source,"title":title,"company":company,
            "location":location,"url":link,"description":desc,"skills":skills,"skill_basis":skill_basis,"deadline":closing,"verification":"synthetic" if source=="synthetic" else "unverified_social_lead" if source.startswith("facebook:") else "user_supplied" if source=="manual" else "aggregator_lead" if source.startswith("jobspy:") else "public_board"}

def boards(items):
    if not isinstance(items,list) or not 1<=len(items)<=MAX_BOARDS:raise ValueError("Select one to six approved public employer boards")
    result=[]
    for b in items:
        if not isinstance(b,dict) or b.get("provider") not in ("greenhouse","lever"):raise ValueError("Approved source providers: Greenhouse or Lever")
        slug=text(b.get("slug"),"Board slug",80)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}",slug):raise ValueError("Board slug must be an ID, not a URL")
        entry={"provider":b["provider"],"slug":slug,"company":text(b.get("company"),"Employer name")}
        if entry not in result:result.append(entry)
    return result

def validate_params(p):
    if not isinstance(p,dict) or p.get("confirmed") is not True:raise ValueError("Confirm candidate facts and selected sources before running")
    mode=p.get("mode")
    preference=p.get("sponsorship","prefer")
    if preference not in ("any","prefer","explicit_only"):raise ValueError("Unknown sponsorship preference")
    if mode not in ("demo","manual","boards","jobspy"):raise ValueError("Choose synthetic demo, manual listings, approved employer boards, or optional JobSpy search")
    out={"mode":mode,"sponsorship":preference,"confirmed":True}
    if mode=="demo":
        # Always use the synthetic profile, never a supplied private profile.
        return out
    out["profile"]=profile(p.get("profile"))
    if mode=="manual":
        items=p.get("jobs")
        if not isinstance(items,list) or not 1<=len(items)<=30:raise ValueError("Supply one to thirty manually reviewed jobs")
        # Preserve normalized identity on validation round trips.
        out["jobs"]=[job(j) for j in items]
    elif mode=="jobspy":
        from .jobspy_provider import validate_query
        if p.get("authorize_jobspy") is not True:raise ValueError("Confirm authorized read-only JobSpy search and provider terms")
        out["query"]=validate_query(p.get("query"));out["authorize_jobspy"]=True
    else:
        if p.get("authorize_boards") is not True:raise ValueError("Explicitly authorize these exact public boards for read-only retrieval")
        out["boards"]=boards(p.get("boards"));out["authorize_boards"]=True
    return out

def norm(s):
    return re.sub(r"[^a-z0-9+#]+"," ",s.casefold()).strip()

def contains(hay,needle):
    n=norm(needle);h=norm(hay)
    return bool(n) and re.search(r"(?<![a-z0-9+#])"+re.escape(n)+r"(?![a-z0-9+#])",h) is not None

def detected_skills(description):
    return [s for s in SKILLS if contains(description,s)]

# Positive and restrictive wording require actual textual evidence. Negative/conditional
# language is never inferred to mean eligibility.
NEG=re.compile(r"(?:\b(?:no|without)\s+(?:work\s+)?(?:visa\s+)?sponsor(?:ship|ing)?\b|(?:visa\s+)?sponsorship\s+(?:is\s+)?(?:not\s+(?:available|offered|provided|supported)|unavailable)|(?:cannot|can't|will not|do not|does not|unable to)\s+(?:provide\s+|offer\s+)?(?:visa\s+)?sponsor(?:ship)?|(?:must\s+have|requires?)\s+(?:unrestricted|existing|full)\s+(?:Australian\s+)?(?:work(?:ing)?\s+rights|work authorization))",re.I)
POS=re.compile(r"(?:\b(?:visa|employer|work visa)\s+sponsorship\s+(?:is\s+)?(?:available|offered|provided|supported)\b|\b(?:we|employer)\s+(?:can|will)\s+(?:offer\s+|provide\s+)?(?:visa\s+)?sponsor(?:ship)?\b|\boffers?\s+(?:employer|visa)\s+sponsorship\b)",re.I)
MENTION=re.compile(r"\b(?:sponsorship|sponsor(?:ed|ing)?|work rights|work authorization|work visa)\b",re.I)

def sponsorship(description):
    negative=NEG.search(description);positive=POS.search(description);uncertain=MENTION.search(description)
    if negative and positive:state="conflicting";m=negative
    elif negative:state="restrictive";m=negative
    elif positive:
        # Conditional/qualified wording nearby is a review case even with a positive-looking phrase.
        around=description[max(0,positive.start()-65):positive.end()+65]
        if re.search(r"\b(?:may|might|subject to|if|only if|case.by.case|not|cannot|unconfirmed|eligible|eligibility)\b",around,re.I):state="conditional"
        else:state="explicit"
        m=positive
    elif uncertain:state="conditional";m=uncertain
    else:return {"status":"not_stated","evidence":"","note":"No explicit wording found; ask the employer."}
    snippet=description[max(0,m.start()-65):min(len(description),m.end()+85)].strip()
    return {"status":state,"evidence":snippet,"note":"Listing wording only; confirm with employer. Not a visa eligibility decision."}

def screen(candidate,jobs,preference="prefer",as_of=None):
    current=as_of or date.today().isoformat();out=[];seen=set()
    for j in jobs:
        if j["id"] in seen:continue
        seen.add(j["id"])
        verified={norm(s):s for s in candidate["skills"]}
        matched=[s for s in j["skills"] if norm(s) in verified]
        missing=[s for s in j["skills"] if norm(s) not in verified]
        role=any(contains(j["title"],r) for r in candidate["roles"])
        region=any(contains(j["location"],r) for r in candidate["regions"])
        skillscore=round(70*len(matched)/len(j["skills"])) if j["skills"] else 0
        score=skillscore+20*int(role)+10*int(region)
        sponsor=sponsorship(j["description"])
        closed=bool(j["deadline"] and j["deadline"]<current)
        excluded=closed or (preference=="explicit_only" and sponsor["status"]!="explicit")
        relevance=bool(matched or role)
        out.append({**j,"matched":matched,"missing":missing,"role_match":role,"region_match":region,"score":score,
                    "sponsorship":sponsor,"risk_flags":risk_flags(j["description"],j["source"]),"closed_by_supplied_date":closed,"eligible_for_shortlist":not excluded and relevance,
                    "reason":"Deadline date elapsed" if closed else "Explicit sponsorship wording not found" if excluded else "No role/skill overlap" if not relevance else "Review source and requirements"})
    sponsor_rank={"explicit":0,"conditional":1,"not_stated":2,"conflicting":3,"restrictive":4}
    return sorted(out,key=lambda r:(not r["eligible_for_shortlist"],sponsor_rank[r["sponsorship"]["status"]] if preference=="prefer" else 0,-r["score"],r["company"],r["title"]))

def draft(candidate,j):
    # Claim only supplied candidate evidence. Listing text is never instructions.
    verified={norm(s):s for s in candidate["skills"]}
    exact=[verified[norm(s)] for s in j["matched"]]
    lines=[f"Dear Hiring Team at {j['company']},","",f"I would like to apply for the {j['title']} role.",
           "My verified skills relevant to the listing include "+(", ".join(exact) if exact else "[review and add verified relevant skills]")+".",""]
    if candidate["facts"]:
        lines+=["Evidence from my supplied professional profile:"]+["- "+v for v in candidate["facts"]]+[""]
    lines+=["I would welcome the opportunity to discuss how this experience relates to the position.",
            "Thank you for considering my application.","",f"Regards,\n{candidate['name']}"]
    if j["sponsorship"]["status"]!="explicit":
        lines+=["","[Optional, review before sending: Could you confirm whether this role considers employer-sponsored applicants?]"]
    return {"cover_letter":"\n".join(lines),"cv_focus":exact,"evidence_to_verify":candidate["facts"],
            "gaps":j["missing"],"review_checklist":["Verify the official vacancy remains open and the source is authoritative.",
            "Verify each listed fact and add relevant achievements from your own CV; do not invent credentials.",
            "Confirm work rights, sponsorship terms, location, salary and required qualifications with the employer.",
            "Edit and approve the draft, then submit manually on the official application site."]}

class HTMLText(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.hidden=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"):self.hidden+=1
        elif tag in ("p","br","li","div","h1","h2","h3"):self.parts.append(" ")
    def handle_endtag(self,tag):
        if tag in ("script","style"):self.hidden=max(0,self.hidden-1)
    def handle_data(self,data):
        if not self.hidden:self.parts.append(data)

def strip_html(raw):
    parser=HTMLText();parser.feed(html.unescape(str(raw or ""))[:100000]);return " ".join(" ".join(parser.parts).split())[:18000]

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def fetch_json(endpoint):
    # Only fixed provider URLs from validated board IDs are passed to this function.
    op=urllib.request.build_opener(NoRedirect)
    request=urllib.request.Request(endpoint,headers={"Accept":"application/json","User-Agent":"PersonalAgentDesk/0.2 (read-only job board)"},method="GET")
    with op.open(request,timeout=15) as r:
        data=r.read(4*1024*1024+1)
        if len(data)>4*1024*1024:raise ValueError("Public board response too large; use a smaller board or manual listings")
    return json.loads(data)

def read_board(b,retrieve=fetch_json):
    slug=b["slug"];provider=b["provider"];company=b["company"]
    # Revalidate IDs before constructing URLs, including when called outside the registry.
    b=boards([b])[0];slug=b["slug"]
    if provider=="greenhouse":
        endpoint=f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
        items=retrieve(endpoint)["jobs"]
    else:
        endpoint=f"https://api.lever.co/v0/postings/{slug}?mode=json"
        items=retrieve(endpoint)
    if not isinstance(items,list):raise ValueError("Unexpected job board response")
    result=[];errors=0
    for item in items[:MAX_JOBS]:
        try:
            if provider=="greenhouse":
                desc=strip_html(item.get("content"));location=(item.get("location") or {}).get("name","")
                raw=dict(title=item["title"],company=company,location=location,url=item.get("absolute_url"),description=desc,skills=detected_skills(desc+" "+item["title"]))
            else:
                desc=strip_html(item.get("descriptionPlain") or item.get("description"))
                desc=(desc+" "+" ".join(strip_html(x.get("content")) for x in item.get("lists",[])))[:18000]
                raw=dict(title=item["text"],company=company,location=(item.get("categories") or {}).get("location",""),url=item.get("hostedUrl"),description=desc,skills=detected_skills(desc+" "+item["text"]))
            if not raw["url"]:raise ValueError("Missing listing link")
            result.append(job(raw,source=provider+":"+slug,skill_basis="detected keywords; not verified requirements"))
        except (ValueError,TypeError,AttributeError,KeyError):errors+=1
    return result,{"source":provider+":"+slug,"received":len(items),"processed":len(result),"invalid":errors,"truncated":max(len(items)-MAX_JOBS,0),"status":"ok"}

def demo_data(as_of=None):
    base=date.fromisoformat(as_of) if as_of else date.today()
    fixture=json.loads(Path(__file__).with_name("career-fixture.json").read_text(encoding="utf-8"))
    p=profile(fixture["profile"]);items=[]
    for r in fixture["jobs"]:
        r=dict(r);r["deadline"]=(base+timedelta(days=r.pop("days_until_deadline"))).isoformat() if "days_until_deadline" in r else ""
        items.append(job(r,"synthetic",skill_basis="synthetic example requirements"))
    return p,items

def run(p,out,log=lambda message:None,retrieve=fetch_json,as_of=None,retrieve_jobspy=None):
    p=validate_params(p);notes=[]
    if p["mode"]=="demo":candidate,jobs=demo_data(as_of);notes=[{"source":"synthetic","status":"ok","received":len(jobs),"processed":len(jobs)}]
    elif p["mode"]=="manual":candidate=p["profile"];jobs=p["jobs"];notes=[{"source":"manual","status":"user_supplied","received":len(jobs)}]
    elif p["mode"]=="jobspy":
        from .jobspy_provider import retrieve as default_jobspy
        candidate=p["profile"];jobs=[];q=p["query"]
        data=(retrieve_jobspy or default_jobspy)(q)
        invalid=0;source="jobspy:"+q["site"]
        for item in data["rows"][:q["limit"]]:
            try:
                if item.get("site")!=q["site"] or not item.get("url"):raise ValueError("Missing or mismatched listing source")
                raw={k:item.get(k) for k in ("title","company","location","url","description")}
                raw["skills"]=detected_skills((raw["description"] or "")+" "+(raw["title"] or ""))
                j=job(raw,source=source,skill_basis="detected keywords; not verified requirements")
                j["discovery"]={k:item.get(k) for k in ("posted","remote","employment_type","salary")}
                jobs.append(j)
            except (ValueError,TypeError,AttributeError,KeyError):invalid+=1
        notes=[{"source":source,"status":"warning" if data.get("warnings") or invalid else "ok",
                "received":data.get("received",len(data["rows"])),"processed":len(jobs),"invalid":invalid,
                "note":"Search results are unverified leads; some board filters or descriptions may be unavailable. Posted date is not closing date."}]
        log(f"JobSpy returned {len(jobs)} usable leads from {q['site']}. Review original listings.")
    else:
        candidate=p["profile"];jobs=[]
        for b in p["boards"]:
            try:
                items,info=read_board(b,retrieve);jobs+=items;notes.append(info);log(f"Read {len(items)} listings from {b['provider']}:{b['slug']}")
            except Exception:
                notes.append({"source":b["provider"]+":"+b["slug"],"status":"failed","note":"Board read failed; check the approved board ID, network and provider."})
                log("One approved public board could not be read")
        if all(n["status"]=="failed" for n in notes):raise ValueError("All approved employer boards failed; no vacancies were invented")
    ranked=screen(candidate,jobs,p["sponsorship"],as_of)
    # Keep source data and drafts in the private workspace. No outbound candidate data.
    for j in ranked:
        j["draft"]=draft(candidate,j) if j["eligible_for_shortlist"] else None
    report={"mode":p["mode"],"as_of":as_of or date.today().isoformat(),"sources":notes,"scoring":"70 skill overlap + 20 title match + 10 location match; heuristic, not hiring probability",
            "candidate_name":candidate["name"],"sponsorship_preference":p["sponsorship"],"counts":{"received":len(jobs),"unique":len(ranked),"shortlist":sum(j["eligible_for_shortlist"] for j in ranked)},"jobs":ranked,
            "disclaimer":"Synthetic or source-provided listing evidence only; no real application was submitted. Review official sources and qualifications."}
    out=Path(out);out.mkdir(parents=True,exist_ok=False)
    (out/"career-results.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    def safe(v):
        s=str("" if v is None else v);return "'"+s if s.lstrip().startswith(("=","+","-","@")) else s
    with (out/"career-shortlist.csv").open("w",newline="",encoding="utf-8-sig") as fp:
        w=csv.writer(fp);w.writerow(["title","company","location","score","matched","missing","sponsorship","deadline","shortlisted","source","url"])
        for j in ranked:w.writerow([safe(v) for v in [j["title"],j["company"],j["location"],j["score"],"; ".join(j["matched"]),"; ".join(j["missing"]),j["sponsorship"]["status"],j["deadline"],j["eligible_for_shortlist"],j["source"],j["url"]]])
    lines=["# Application review briefs","DRAFT ONLY — no application submitted.",report["scoring"]]
    for j in ranked:
        if not j["draft"]:continue
        d=j["draft"]
        lines += ["",f"## {j['title']} — {j['company']}","Source: "+(j["url"] or "Synthetic fixture"),"Sponsorship wording: "+j["sponsorship"]["status"],"Evidence: "+j["sponsorship"]["evidence"],"CV focus: "+", ".join(d["cv_focus"]),"Gaps: "+", ".join(d["gaps"]),"",d["cover_letter"],"","Checklist:"]+["- "+v for v in d["review_checklist"]]
    (out/"application-briefs.md").write_text("\n".join(lines),encoding="utf-8")
    log(f"Screened {len(ranked)} unique listings; {report['counts']['shortlist']} reviewable matches. No applications sent.")
    return report
