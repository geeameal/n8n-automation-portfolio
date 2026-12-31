"""Separate deterministic application preparation tool. No network, credential access or sending."""
import hashlib,json,re,textwrap,zipfile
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
       "skills":strings(candidate.get("skills",[]),"Verified skills",80,120)}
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
    return {"candidate":{"name":"Demo Candidate","contact":"demo@example.invalid","skills":["GIS","QGIS","Python","SQL"],
        "experience":["GIS Assistant — Synthetic Mapping Studio (2023–2025); produced test maps."],"education":["Example degree — Fictional Institute"],
        "credentials":["Synthetic training course — demo only"],"projects":["Developed Python and QGIS scripts for synthetic road geometry."],"facts":["Created mock monitoring reports with Python."]},
        "notice":{"title":"GIS Analyst","company":"Synthetic Infrastructure Lab","url":"","deadline":"","requirements":["QGIS","Python","ArcGIS"],
        "attachments":["CV","Cover letter","Proof of qualification"],"recipient":""}}

def prepare(params):
    p=validate_params(params);synthetic=p["mode"]=="synthetic";data=fixture() if synthetic else p
    c,j=data["candidate"],data["notice"]
    matched=[s for s in c["skills"] if any(norm(s)==norm(r) for r in j["requirements"])]
    gaps=[r for r in j["requirements"] if not any(norm(s)==norm(r) for s in c["skills"])]
    # Reorder substantiated facts by literal skill overlap; never remove career history or invent claims.
    order=lambda entries:sorted(entries,key=lambda f:-sum(contains(f,s) for s in matched))
    skills=matched+[s for s in c["skills"] if s not in matched]
    def paragraphs(title,body):return [(title,"heading")]+[(x,"body") for x in body] if body else []
    cv=[(c["name"],"title")]
    if c["contact"]:cv.append((c["contact"],"body"))
    cv+=paragraphs("Skills",[", ".join(skills)])
    for k,label in [("experience","Experience"),("education","Education"),("credentials","Professional credentials"),("projects","Selected projects"),("facts","Additional evidence")]:
        cv+=paragraphs(label,order(c[k]))
    evidence=order(c["experience"]+c["projects"]+c["facts"])
    relevant=[f for f in evidence if any(contains(f,s) for s in matched)][:3]
    letter=[(c["name"],"title"),("Application for "+j["title"],"heading"),("Dear Hiring Team at "+j["company"]+",","body"),
            ("I am writing to express my interest in the "+j["title"]+" position.","body")]
    if matched:letter.append(("My verified skills relevant to the stated keywords include "+", ".join(matched)+".","body"))
    else:letter.append(("I would welcome the opportunity to discuss my professional experience in relation to your requirements.","body"))
    if relevant:letter+=paragraphs("Relevant evidence",relevant)
    letter+=[("Thank you for considering my application. I would welcome the opportunity to discuss my experience and the role's requirements.","body"),("Regards, "+c["name"],"body")]
    if synthetic:
        cv.insert(0,("SYNTHETIC EXAMPLE — NOT FOR SUBMISSION","heading"));letter.insert(0,("SYNTHETIC EXAMPLE — NOT FOR SUBMISSION","heading"))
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
    # Minimal OOXML package using no paid API or dependency. Plain paragraphs are editable.
    def p(t,k):
        size=34 if k=="title" else 24 if k=="heading" else 22
        bold="<w:b/>" if k!="body" else ""
        return f'<w:p><w:pPr><w:spacing w:after="100"/></w:pPr><w:r><w:rPr>{bold}<w:sz w:val="{size}"/></w:rPr><w:t xml:space="preserve">{escape(t)}</w:t></w:r></w:p>'
    doc='<?xml version="1.0" encoding="UTF-8" standalone="yes"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join(p(*x) for x in paras)+'<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="900" w:right="1000" w:bottom="900" w:left="1000"/></w:sectPr></w:body></w:document>'
    content='''<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'''
    rel='''<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'''
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        for n,v in [("[Content_Types].xml",content),("_rels/.rels",rel),("word/document.xml",doc)]:z.writestr(n,v)

def html_doc(paras):
    tags={"title":"h1","heading":"h2","body":"p"}
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Application document</title><style>@page{size:A4;margin:18mm}body{font:11pt Arial,sans-serif;max-width:174mm;margin:auto;color:#202d38}h1{font-size:20pt;margin:0 0 8pt}h2{font-size:13pt;margin:12pt 0 4pt;break-after:avoid}p{margin:0 0 6pt;white-space:pre-wrap;overflow-wrap:anywhere}</style>'+''.join(f'<{tags[k]}>{escape(t)}</{tags[k]}>' for t,k in paras)+'</html>'

def pdf(paras,path):
    # Type 1 Helvetica (WinAnsi). Fail explicitly for unsupported characters; HTML/DOCX retain full Unicode.
    pages=[];lines=[];y=785
    for t,k in paras:
        size=18 if k=="title" else 13 if k=="heading" else 11
        font="F2" if k!="body" else "F1"
        for line in textwrap.wrap(t,width=27 if k=="title" else 37 if k=="heading" else 46) or [""]:
            if y<55:pages.append(lines);lines=[];y=785
            raw=line.encode("cp1252");esc=raw.replace(b"\\",b"\\\\").replace(b"(",b"\\(").replace(b")",b"\\)")
            lines.append(f"BT /{font} {size} Tf 48 {y} Td (".encode()+esc+b") Tj ET")
            y-=size+5
        y-=5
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
