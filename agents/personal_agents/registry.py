"""Explicit tool registry and parameter validation; commands never become code."""
import math,re
from datetime import datetime,timezone
TOOLS={"technical_description":{"label":"Technical description generator","required":["polygon_id","centerline_id","project_name","location","project_crs","tie_reference","starting_corner","prepared_by","page_size","confirmed"]},
       "application_prepare":{"label":"Application preparation","required":["mode","confirmed"]},
       "career_search":{"label":"Career opportunity screening","required":["mode","confirmed"]},
       "reminder":{"label":"Secretary reminder","required":["message"]},"todo":{"label":"Secretary task","required":["message"]},"catalog_scan":{"label":"Refresh dataset catalog","required":[]}}
def clean_text(v,name,limit=160):
    if not isinstance(v,str) or not v.strip() or len(v)>limit or any(ord(c)<32 for c in v): raise ValueError(f"{name} is required (max {limit} characters)")
    return v.strip()
def utc_time(value):
    if value in (None,""): return None
    if not isinstance(value,str): raise ValueError("Date must be ISO 8601 with timezone")
    try:
        dt=datetime.fromisoformat(value.replace("Z","+00:00"))
        if dt.tzinfo is None: raise ValueError()
        return dt.astimezone(timezone.utc).isoformat(timespec="seconds")
    except ValueError: raise ValueError("Date must be ISO 8601 with explicit timezone") from None
def now(): return datetime.now(timezone.utc).isoformat(timespec="seconds")
def epsg(v,name):
    v=clean_text(v,name,20).upper()
    if not re.fullmatch(r"(EPSG|ESRI):[1-9]\d{2,6}",v): raise ValueError(f"{name}: enter an explicit EPSG or ESRI authority code")
    return v
def number(v,name):
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v): raise ValueError(f"{name} must be a finite number")
    return float(v)
def validate(tool,p,catalog):
    if tool not in TOOLS or not isinstance(p,dict): raise ValueError("Unknown tool or invalid parameters")
    if tool=="catalog_scan": return {},{}
    if tool=="application_prepare":
        from .application import validate_params
        return validate_params(p),{}
    if tool=="career_search":
        from .career import validate_params
        return validate_params(p),{}
    if tool in ("todo","reminder"): return {"message":clean_text(p.get("message"),"Task message",500)},{}
    out={}
    for k in ("project_name","location","tie_reference","prepared_by"): out[k]=clean_text(p.get(k),k,120)
    out["project_crs"]=epsg(p.get("project_crs"),"Project CRS")
    start=p.get("starting_corner")
    if not isinstance(start,int) or isinstance(start,bool) or not 1<=start<=100000: raise ValueError("Starting corner must be a positive integer")
    out["starting_corner"]=start
    if p.get("page_size") not in ("A4","A3"): raise ValueError("Choose A4 or A3 landscape")
    out["page_size"]=p["page_size"]
    out["layout_preference"]=p.get("layout_preference","detail")
    if out["layout_preference"] not in ("detail","context"): raise ValueError("Select detail or context layout")
    if p.get("confirmed") is not True: raise ValueError("Confirm selected inputs, verified tie coordinates and appropriate CRS")
    out["confirmed"]=True
    slug=p.get("output_folder") or "technical-descriptions"
    if not isinstance(slug,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,48}",slug): raise ValueError("Output folder must be a simple name within this workspace")
    out["output_folder"]=slug
    ds={}
    def select(key,kind):
        id=p.get(key+"_id")
        entry=catalog.get(id) if isinstance(id,str) else None
        if not entry or not entry["crs_valid"] or entry["feature_count"]!=1 and kind!="Raster" or not entry["geometry"].startswith(kind): raise ValueError(f"Select one confirmed {key} dataset with valid CRS and exactly one feature")
        ds[key]=entry
        out[key+"_id"]=id
    select("polygon","Polygon");select("centerline","LineString")
    if p.get("tie_id"): select("tie","Point")
    else:
        out.update(tie_x=number(p.get("tie_x"),"Tie X"),tie_y=number(p.get("tie_y"),"Tie Y"),tie_crs=epsg(p.get("tie_crs"),"Tie CRS"))
    if p.get("imagery_id"):
        if p.get("imagery_authorized") is not True: raise ValueError("Confirm authorization to use local imagery")
        select("imagery","Raster");out["imagery_authorized"]=True
    return out,ds
def interpret(command):
    text=clean_text(command,"Command",500)
    lower=text.lower()
    if "technical description" in lower or "tie line" in lower or "bearing" in lower:
        return "technical_description",text
    if lower.startswith(("remind ","reminder ","remind me ")): return "reminder",text
    if re.search(r"\b(?:prepare|tailor|draft|generate|build)\b",lower) and re.search(r"\b(?:application(?: package)?|cover letter|cv|resume)\b",lower): return "application_prepare",text
    if re.search(r"\b(jobs?|vacanc(?:y|ies)|career|hiring|employment|recruitment|job applications?|cover letter|cv|resume|sponsorship)\b",lower): return "career_search",text
    return "todo",text
