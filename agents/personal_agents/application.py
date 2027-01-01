"""Separate deterministic application preparation tool. No network, credential access or sending."""
import base64,hashlib,io,json,re,textwrap,zipfile
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape
from .career import text,strings,url,deadline,contains,norm

OUTPUTS={"application-package.zip","tailored-cv.docx","tailored-cv.pdf","cover-letter.docx","cover-letter.pdf","application-email.txt","review-checklist.txt","application-preview.json","cv-print.html","letter-print.html"}
REQUIRED=["tailored-cv.docx","cover-letter.docx","application-email.txt","review-checklist.txt","application-preview.json","cv-print.html","letter-print.html","application-package.zip"]
SECTIONS=("experience","education","credentials","projects","facts")

def validate_params(p):
    if not isinstance(p,dict) or p.get("confirmed") is not True:raise ValueError("Confirm the verified candidate details and selected opportunity")
    mode=p.get("mode","manual")
    if mode not in ("manual","synthetic"):raise ValueError("Unknown preparation mode")
    if mode=="synthetic":return {"mode":"synthetic","confirmed":True}
    candidate=p.get("candidate")
    notice=p.get("notice")
    if not isinstance(candidate,dict) or not isinstance(notice,dict):raise ValueError("Candidate record and vacancy are required")
    c={"name":text(candidate.get("name"),"Candidate name",120),"contact":text(candidate.get("contact"),"Optional public contact details",250,True),
       "skills":strings(candidate.get("skills",[]),"Verified skills",80,120),
       "headline":text(candidate.get("headline"),"Professional headline",160,True),"summary":text(candidate.get("summary"),"Verified professional summary",800,True)}
    if not c["skills"]:raise ValueError("Provide at least one verified skill")
    for k in SECTIONS:c[k]=strings(candidate.get(k,[]),k,30,500)
    if not any(c[k] for k in SECTIONS):raise ValueError("Provide at least one verified experience, qualification, project or evidence item")
    j={"title":text(notice.get("title"),"Position",180),"company":text(notice.get("company"),"Employer",180),"url":url(notice.get("url")),
       "deadline":deadline(notice.get("deadline")),"requirements":strings(notice.get("requirements",[]),"Job requirements or review keywords",80,180),
       "attachments":strings(notice.get("attachments",[]),"Required attachments",40,180),
       "recipient":text(notice.get("recipient"),"Verified application email",254,True)}
    if any("\n" in j[k] or "\r" in j[k] for k in ("title","company","recipient")):raise ValueError("Position, employer and recipient must be single-line values")
    if not j["url"]:raise ValueError("Real opportunities require an original HTTPS listing link")
    if j["recipient"] and not re.fullmatch(r"[^\s@<>;,]+@[^\s@<>;,]+\.[^\s@<>;,]+",j["recipient"]):raise ValueError("Enter one verified email address, or leave blank for portal submission")
    if j["deadline"] and j["deadline"]<date.today().isoformat():raise ValueError("Supplied deadline has elapsed")
    return {"confirmed":True,"mode":"manual","candidate":c,"notice":j}

def fixture():
    return json.loads(Path(__file__).with_name("application-fixture.json").read_text(encoding="utf-8"))

def prepare(params):
    p=validate_params(params);synthetic=p["mode"]=="synthetic";data=fixture() if synthetic else p
    c,j=data["candidate"],data["notice"]
    matched=[s for s in c["skills"] if any(norm(s)==norm(r) for r in j["requirements"])]
    gaps=[r for r in j["requirements"] if not any(norm(s)==norm(r) for s in c["skills"])]
    # Preserve supplied experience/education chronology; prioritize matched duties within each role and projects by overlap.
    order=lambda entries:sorted(entries,key=lambda f:-sum(contains(f,s) for s in matched))
    skills=matched+[s for s in c["skills"] if s not in matched]
    def paragraphs(title,body):return [(title,"heading")]+[(x,"item") for x in body] if body else []
    def role_parts(entry):
        parts=[s.strip() for s in entry.split(";")]
        return parts if len(parts)>1 and (" — " in parts[0] or " – " in parts[0]) and all(parts) else None
    def experience_section(entries):
        if not entries:return []
        result=[("Professional experience","heading")]
        for entry in entries:
            parts=role_parts(entry)
            if parts:
                result.append((parts[0],"role"))
                result.extend((part,"bullet") for part in order(parts[1:]))
            else:result.append((entry,"item"))
        return result
    cv=[(c["name"],"title")]
    if c.get("headline"):cv.append((c["headline"],"headline"))
    if c["contact"]:cv.append((c["contact"],"contact"))
    if c.get("summary"):cv += [("Professional summary","heading"),(c["summary"],"summary")]
    cv+=experience_section(c["experience"])
    cv+=paragraphs("Technical skills",[", ".join(skills)])
    for k,label in [("education","Education"),("credentials","Professional credentials"),("projects","Selected projects"),("facts","Additional experience")]:
        cv+=paragraphs(label,order(c[k]) if k in ("projects","facts") else c[k])
    verb=re.compile(r"^(?:Developed|Created|Built|Designed|Prepared|Produced|Managed|Led|Coordinated|Conducted|Implemented|Automated|Analyzed|Analysed|Mapped|Maintained|Supported|Delivered|Reviewed|Processed|Collected|Evaluated|Configured|Integrated|Monitored|Tested|Documented|Generated|Performed|Organized|Organised|Trained|Assisted)\b",re.I)
    def sentence(f,also=False):
        t=f.strip().rstrip(".!?")
        if re.match(r"^I\s+",t,re.I):return ("I also "+t[2:] if also else t)+"."
        if verb.match(t):return ("I also " if also else "I ")+t[0].lower()+t[1:]+"."
        return None
    duties=[part for entry in c["experience"] for part in (role_parts(entry)[1:] if role_parts(entry) else [entry])]
    evidence=[f for f in order(c["projects"]+c["facts"]+duties) if any(contains(f,s) for s in matched)]
    first=next((f for f in evidence if sentence(f)),None)
    second=next((f for f in evidence if f!=first and sentence(f,True)),None)
    skill_list=", ".join(matched[:-1])+", and "+matched[-1] if len(matched)>2 else " and ".join(matched)
    opening="I am applying for the "+j["title"]+" position at "+j["company"]+"."+(" My skills in "+skill_list+" align with the requirements of the role." if skill_list else "")
    letter=[(c["name"],"title")]
    if c["contact"]:letter.append((c["contact"],"contact"))
    letter += [("Application for "+j["title"],"subject"),("Dear Hiring Manager,","salutation"),(opening,"body")]
    if first:letter.append(("For example, "+sentence(first)+(" "+sentence(second,True) if second else ""),"body"))
    elif skill_list:letter.append(("I would welcome the opportunity to put these skills to work and learn more about the needs of your team.","body"))
    letter += [("Thank you for considering my application. I would be glad to discuss how my background could support your team.","body"),("Sincerely,\n"+c["name"],"signature")]
    if synthetic:
        cv.insert(0,("SYNTHETIC EXAMPLE — NOT FOR SUBMISSION","notice"));letter.insert(0,("SYNTHETIC EXAMPLE — NOT FOR SUBMISSION","notice"))
    check=["DRAFT PACKAGE — REVIEW BEFORE SUBMISSION","Position: "+j["title"]+" — "+j["company"],"Original listing: "+(j["url"] or "Synthetic fixture"),"Deadline: "+(j["deadline"] or "Not stated; verify"),
        "Matched keywords: "+(", ".join(matched) or "None; review"),"Unverified requirements: "+(", ".join(gaps) or "None detected; verify actual requirements"),
        "Confirm location, work hours/time zone, compensation, actual work rights and availability. Remote does not imply flexible hours.",
        "Verify listing is current and employer/recipient legitimate. Do not pay application fees.",
        "Review CV chronology, contact details, achievements, licensing and education. Do not change facts to match the listing.",
        "Required attachments (not attached or verified by tool):"]+["[ ] "+a for a in j["attachments"]]+["[ ] Review generated CV and cover letter","[ ] Select actual supporting documents separately","[ ] Confirm recipient/portal and submit manually","[ ] Record submission only after it actually occurs"]
    email="TO: "+(j["recipient"] or "[Verify email or use original portal]")+"\nSUBJECT: Application — "+j["title"]+"\n\nDear Hiring Team,\n\nI would like to apply for the "+j["title"]+" position at "+j["company"]+". Please find my application materials for your review.\n\nThank you for your consideration.\n\nRegards,\n"+c["name"]+"\n\n[DRAFT: Verify attachments and recipient before sending.]"
    if synthetic:email="SYNTHETIC EXAMPLE — NOT FOR SUBMISSION\n"+email
    return {"synthetic":synthetic,"notice":j,"matched":matched,"gaps":gaps,"cv":cv,"letter":letter,"email":email,"checklist":check}

def docx(paras,path):
    # Complete generic Word template generated by python-docx; retain all styles,
    # settings, theme, font table, document relationships and package properties.
    template=json.loads(Path(__file__).with_name("docx-template.json").read_text(encoding="utf-8"))
    if template.get("version")!=3:raise ValueError("Unsupported Word template")
    def paragraph(t,k):
        content="<w:br/>".join('<w:t xml:space="preserve">'+escape(line)+'</w:t>' for line in t.split("\n"))
        return '<w:p><w:pPr><w:pStyle w:val="'+template["style_ids"].get(k,"Normal")+'"/></w:pPr><w:r>'+template['run_properties'].get(k,template['run_properties']['body'])+content+'</w:r></w:p>'
    doc=template["prefix"]+"".join(paragraph(*pair) for pair in paras)+template["suffix"]
    with zipfile.ZipFile(io.BytesIO(base64.b64decode(template["archive"]))) as source, zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        for info in source.infolist():z.writestr(info,doc.encode("utf-8") if info.filename=="word/document.xml" else source.read(info))

def html_doc(paras):
    tags={"headline":"p","summary":"p","role":"p","bullet":"p","title":"h1","heading":"h2","subject":"h2","notice":"p","contact":"p","item":"p","body":"p","salutation":"p","signature":"p"}
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Application document</title><style>@page{size:A4;margin:20mm}body{font:11pt Arial,sans-serif;max-width:170mm;margin:auto;color:#222}h1{font-size:22pt;color:#182d43;margin:0 0 3pt}h2{font-size:12pt;color:#182d43;margin:9pt 0 3pt;break-after:avoid}p{margin:0 0 8pt;white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.12}.contact{font-size:10pt;color:#404b56}.notice{color:#9c382a;font-weight:bold;font-size:9pt}.subject{font-size:12pt;margin:8pt 0 12pt}.item{font-size:10.5pt;margin-bottom:4pt}.headline{font-size:12pt;font-weight:bold;color:#404b56;margin-bottom:3pt}.summary{margin-bottom:6pt}.role{font-weight:bold;margin:4pt 0 3pt;break-after:avoid}.bullet{padding-left:12pt;text-indent:-10pt;margin-bottom:3pt}.bullet::before{content:"•  "}.signature{margin-top:6pt}</style>'+''.join(f'<{tags[k]} class="{k}">{escape(t)}</{tags[k]}>' for t,k in paras)+'</html>'

def pdf(paras,path):
    # Type 1 Helvetica (WinAnsi). Fail explicitly for unsupported characters; HTML/DOCX retain full Unicode.
    metrics={"headline":(12,True,0,3),"summary":(11,False,0,6),"role":(11,True,4,3),"bullet":(10.5,False,0,3),"title":(22,True,0,3),"heading":(12,True,10,4),"contact":(10,False,0,8),"item":(10.5,False,0,4),"subject":(12,True,8,12),"notice":(9,True,0,8),"salutation":(11,False,0,10),"signature":(11,False,6,0),"body":(11,False,0,8)}
    pages=[];lines=[];y=777
    for t,k in paras:
        size,bold,before,after=metrics[k]
        font="F2" if bold else "F1";width=int(480/(size*.72))
        wrapped=[line for part in t.splitlines() for line in (textwrap.wrap(part,width=width) or [""])] or [""]
        if y-before-size*(len(wrapped)+(2 if k in ("heading","title","role") else 0))<62 and k not in ("body","item","bullet","summary") and lines:pages.append(lines);lines=[];y=777
        y-=before
        for index,line in enumerate(wrapped):
            if y<62:pages.append(lines);lines=[];y=777
            raw=(("• " if index==0 else "   ")+line if k=="bullet" else line).encode("cp1252");esc=raw.replace(b"\\",b"\\\\").replace(b"(",b"\\(").replace(b")",b"\\)")
            lines.append(f"BT /{font} {size} Tf 57 {y} Td (".encode()+esc+b") Tj ET")
            y-=size*1.18
        y-=after
    if lines:pages.append(lines)
    objects=[b"<< /Type /Catalog /Pages 2 0 R >>",b"",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    pageids=[]
    for lines in pages:
        pid=len(objects)+1;pageids.append(pid);stream=b"\n".join(lines)
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {pid+1} 0 R >>".encode())
        objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode()+stream+b"\nendstream")
    objects[1]=f"<< /Type /Pages /Count {len(pageids)} /Kids [{' '.join(str(n)+' 0 R' for n in pageids)}] >>".encode()
    out=bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");offsets=[0]
    for i,obj in enumerate(objects,1):offsets.append(len(out));out.extend(f"{i} 0 obj\n".encode()+obj+b"\nendobj\n")
    xref=len(out);out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for n in offsets[1:]:out.extend(f"{n:010} 00000 n \n".encode())
    out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode());path.write_bytes(out)

def run(params,out,log=lambda msg:None):
    result=prepare(params);out=Path(out);out.mkdir(parents=True,exist_ok=False);warnings=[]
    for stem,htmlname,key in [("tailored-cv","cv-print","cv"),("cover-letter","letter-print","letter")]:
        docx(result[key],out/(stem+".docx"))
        (out/(htmlname+".html")).write_text(html_doc(result[key]),encoding="utf-8")
        try:pdf(result[key],out/(stem+".pdf"))
        except UnicodeEncodeError:warnings.append(stem+": PDF unavailable for unsupported script; use printable HTML or DOCX and export to PDF. No characters removed.")
    result["warnings"]=warnings
    (out/"application-email.txt").write_text(result["email"],encoding="utf-8")
    (out/"review-checklist.txt").write_text("\n".join(result["checklist"]+warnings),encoding="utf-8")
    (out/"application-preview.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
    with zipfile.ZipFile(out/"application-package.zip","w",zipfile.ZIP_DEFLATED) as z:
        for name in sorted(OUTPUTS-{"application-package.zip"}):
            if (out/name).is_file():z.write(out/name,name)
    log("Draft application package generated. No supporting credentials attached or application sent.")
    return result

def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
