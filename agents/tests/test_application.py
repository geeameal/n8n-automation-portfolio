"""Synthetic application agent, file integrity and approval gate. No outbound requests."""
import json, tempfile, unittest, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from personal_agents.application import run, prepare, fixture, digest, validate_params
from personal_agents.registry import interpret
from personal_agents.coordinator import Coordinator

class ApplicationTests(unittest.TestCase):
    def test_router_and_validation(self):
        self.assertEqual(interpret("Prepare a CV and application package")[0],"application_prepare")
        self.assertEqual(interpret("Find GIS jobs")[0],"career_search")
        with self.assertRaises(ValueError):validate_params({"mode":"synthetic"})
        data=fixture();p={"mode":"manual","confirmed":True,**data}
        with self.assertRaises(ValueError):validate_params(p)
        p["notice"]["url"]="https://example.invalid/job"
        p["notice"]["recipient"]="test@example.invalid\ncc:other@example.invalid"
        with self.assertRaises(ValueError):validate_params(p)
        p["notice"]["recipient"]=""
        p["notice"]["deadline"]="2001-01-01"
        with self.assertRaises(ValueError):validate_params(p)

    def test_package_and_no_invented_facts(self):
        with tempfile.TemporaryDirectory() as t:
            out=Path(t)/"result";r=run({"mode":"synthetic","confirmed":True},out)
            self.assertEqual(r["matched"],["QGIS","Python"]);self.assertEqual(r["gaps"],["ArcGIS"])
            self.assertTrue(r["synthetic"])
            self.assertNotIn("ArcGIS", " ".join(x[0] for x in r["cv"]))
            self.assertEqual(sum(k=="role" for _,k in r["cv"]),2)
            self.assertEqual(sum(k=="bullet" for _,k in r["cv"]),5)
            for field in ("headline","summary"):
                self.assertIn((fixture()["candidate"][field],field),r["cv"])
            for entry in fixture()["candidate"]["experience"]:
                for part in entry.split(";"):self.assertIn(part.strip(),[t for t,k in r["cv"]])
            letter=" ".join(x[0] for x in r["letter"])
            self.assertIn("I developed Python and QGIS scripts",letter)
            self.assertNotIn("Relevant evidence",letter)
            self.assertNotIn("ArcGIS",letter)
            self.assertIn("SYNTHETIC",r["email"]);self.assertIn("not attached", " ".join(r["checklist"]))
            with zipfile.ZipFile(out/"application-package.zip") as z:
                self.assertIsNone(z.testzip());self.assertIn("tailored-cv.pdf",z.namelist())
            for stem in ["tailored-cv","cover-letter"]:
                with zipfile.ZipFile(out/(stem+".docx")) as z:
                    self.assertIsNone(z.testzip())
                    self.assertTrue({"[Content_Types].xml","_rels/.rels","word/document.xml","word/styles.xml","word/settings.xml","word/_rels/document.xml.rels","word/theme/theme1.xml"} <= set(z.namelist()))
                    doc=ET.fromstring(z.read("word/document.xml"))
                    ns={"w":"http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
                    words=" ".join(x.text or "" for x in doc.findall(".//w:t",ns))
                    self.assertIn("Demo Candidate",words)
                    self.assertIn("Professional experience" if stem=="tailored-cv" else "Dear Hiring Manager,",words)
                    self.assertGreater(len(words),150)
                    self.assertGreater(len(doc.findall(".//w:pStyle",ns)),1)
                    for part in doc.findall(".//w:r",ns):
                        self.assertEqual(part.find("w:rPr/w:i",ns).get("{"+ns["w"]+"}val"),"0")
                self.assertTrue((out/(stem+".pdf")).read_bytes().startswith(b"%PDF-1.4"))
            self.assertEqual(len(digest(out/"application-package.zip")),64)

    def test_targeted_duties_keep_master_and_job_history(self):
        from personal_agents.application import prepare
        source=fixture()
        source["candidate"]["experience"]=[
            "Analyst — Test Studio (2020–2023); Prepared printed reports.; Developed Python scripts.",
            "Clerk — Test Workshop (2018–2020); Maintained records."
        ]
        source["notice"]["url"]="https://example.invalid/job"
        source["notice"]["requirements"]=["Python","Unverified skill"]
        original=json.dumps(source)
        r=prepare({"mode":"manual","confirmed":True,**source})
        cv=r["cv"]
        self.assertLess(cv.index(("Developed Python scripts.","bullet")),cv.index(("Prepared printed reports.","bullet")))
        self.assertLess(cv.index(("Analyst — Test Studio (2020–2023)","role")),cv.index(("Clerk — Test Workshop (2018–2020)","role")))
        self.assertEqual(json.dumps(source),original)
        self.assertEqual(r["gaps"],["Unverified skill"])
        self.assertNotIn("Unverified skill"," ".join(t for t,k in cv))

    def test_unicode_fallback_and_escaping(self):
        with tempfile.TemporaryDirectory() as t:
            p={"mode":"manual","confirmed":True,**fixture()};p["candidate"]["name"]="Test 中文 & <Example>";p["notice"]["url"]="https://example.invalid/jobs"
            out=Path(t)/"result";r=run(p,out)
            self.assertEqual(len(r["warnings"]),2);self.assertFalse((out/"tailored-cv.pdf").exists())
            self.assertIn("中文 &amp; &lt;Example&gt;",(out/"cv-print.html").read_text())
            with zipfile.ZipFile(out/"tailored-cv.docx") as z:ET.fromstring(z.read("word/document.xml"))

    def test_coordinator_and_versioned_review(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);co=Coordinator(root,[]);st=co.store
            p={"mode":"manual","confirmed":True,**fixture()};p["notice"]["url"]="https://example.invalid/job"
            id=st.create("application_prepare","Example",p);row=st.claim();co.execute(row)
            self.assertEqual(st.get(id)["status"],"completed")
            r=co.application_report(id);self.assertIsNone(r["review"])
            self.assertIn("application-package.zip",co.outputs(id))
            with self.assertRaises(ValueError):st.record_application_submission(id,r["digest"],"manual reference")
            st.approve_application(id,r["digest"])
            with self.assertRaises(ValueError):st.record_application_submission(id,"0"*64,"manual reference")
            st.record_application_submission(id,r["digest"],"manually recorded test")
            self.assertTrue(co.application_report(id)["review"]["submitted"])
            with self.assertRaises(ValueError):st.record_application_submission(id,r["digest"],"duplicate")
            with self.assertRaises(ValueError):co.file(id,"../../access.json")

    def test_authenticated_review_endpoint(self):
        import http.cookiejar, socket, subprocess, sys, time, urllib.request, urllib.error
        from personal_agents.server import initialize
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"personal";sock=socket.socket();sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
            initialize(root,"personal",[],False,external=True,port=port)
            secret=json.loads((root/"access.json").read_text())
            with (Path(t)/"server.log").open("w") as log:
                proc=subprocess.Popen([sys.executable,"-m","personal_agents.server","serve","--root",str(root)],stdout=log,stderr=log)
                opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
                base=f"http://127.0.0.1:{port}";csrf=""
                def req(path,body=None,headers=None):
                    hdr={"Content-Type":"application/json","X-CSRF-Token":csrf};hdr.update(headers or {})
                    with opener.open(urllib.request.Request(base+path,None if body is None else json.dumps(body).encode(),hdr),timeout=3) as response:return json.loads(response.read())
                try:
                    for _ in range(50):
                        try:req("/api/session");break
                        except OSError:time.sleep(.1)
                    else:self.fail("Server failed to start")
                    csrf=req("/api/login",{"key":secret["login_key"]})["csrf"]
                    id=req("/api/command",{"command":"Prepare application package"})["id"]
                    req("/api/tasks/"+id+"/submit",{"params":{"mode":"synthetic","confirmed":True}})
                    req("/api/tick",{},{"Authorization":"Bearer "+secret["integration_token"]})
                    for _ in range(50):
                        row=next(t for t in req("/api/tasks") if t["id"]==id)
                        if row["status"] in ("completed","failed"):break
                        time.sleep(.1)
                    self.assertEqual(row["status"],"completed")
                    r=req("/api/application/results/"+id);body={"task_id":id,"digest":r["digest"],"confirmed":True}
                    with self.assertRaises(urllib.error.HTTPError):req("/api/application/approve",body,{"X-CSRF-Token":"bad"})
                    with self.assertRaises(urllib.error.HTTPError):req("/api/application/approve",{**body,"digest":"bad"})
                    req("/api/application/approve",body)
                    self.assertTrue(req("/api/application/results/"+id)["review"]["approved"])
                    with self.assertRaises(urllib.error.HTTPError):req("/api/application/record-submission",{**body,"note":"fake"})
                    with opener.open(base+"/api/files/"+id+"/application-package.zip") as f:self.assertEqual(f.read(2),b"PK")
                finally:
                    (root/"stop.request").touch()
                    try:proc.wait(8)
                    except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=="__main__":unittest.main()
