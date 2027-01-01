"""Real QGIS end-to-end tests; skipped automatically if PyQGIS is unavailable."""
import importlib.util,unittest,tempfile,subprocess,sys,json,os,time,urllib.request,urllib.error,http.cookiejar,socket,shutil,csv
from pathlib import Path
from personal_agents.server import initialize

@unittest.skipUnless(importlib.util.find_spec("qgis"),"PyQGIS integration requires actual QGIS Python")
class QgisE2E(unittest.TestCase):
    def test_authenticated_coordinator_outputs(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"personal";sock=socket.socket();sock.bind(("127.0.0.1",0));port=sock.getsockname()[1];sock.close()
            initialize(root,"personal",[],True,port=port)
            env=dict(os.environ,QT_QPA_PLATFORM="offscreen")
            with (Path(d)/"server.log").open("w") as log:
                server=subprocess.Popen([sys.executable,"-m","personal_agents.server","serve","--root",str(root)],stdout=log,stderr=log,env=env)
                jar=http.cookiejar.CookieJar();opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
                base=f"http://127.0.0.1:{port}";csrf=""
                def req(path,body=None,headers=None):
                    h={"Content-Type":"application/json","X-CSRF-Token":csrf};h.update(headers or {})
                    with opener.open(urllib.request.Request(base+path,None if body is None else json.dumps(body).encode(),h),timeout=5) as r:
                        return json.loads(r.read())
                def wait(id):
                    for _ in range(100):
                        row=next(t for t in req("/api/tasks") if t["id"]==id)
                        if row["status"] in ("completed","failed"):return row
                        time.sleep(.3)
                    self.fail("task timed out")
                try:
                    for _ in range(50):
                        try:req("/api/session");break
                        except OSError:time.sleep(.1)
                    else:self.fail("Dashboard failed to start")
                    with self.assertRaises(urllib.error.HTTPError) as e:req("/api/tasks")
                    self.assertEqual(e.exception.code,401)
                    key=json.loads((root/"access.json").read_text());csrf=req("/api/login",{"key":key["login_key"]})["csrf"]
                    with self.assertRaises(urllib.error.HTTPError) as e:req("/api/catalog/scan",{},{"X-CSRF-Token":"wrong"})
                    self.assertEqual(e.exception.code,403)
                    id=req("/api/catalog/scan",{})["id"];self.assertEqual(wait(id)["status"],"completed")
                    ds=req("/api/catalog");self.assertEqual(len(ds),3)
                    def find(name):return next(x["id"] for x in ds if x["name"]==name)
                    id=req("/api/command",{"command":"Generate the technical description for synthetic FMR"})["id"]
                    self.assertEqual(next(t for t in req("/api/tasks") if t["id"]==id)["status"],"awaiting_input")
                    p=dict(project_name="Synthetic FMR",location="Synthetic test",polygon_id=find("formation"),centerline_id=find("centerline"),tie_id=find("tie"),project_crs="EPSG:32651",tie_reference="Synthetic—not BLLM",starting_corner=1,prepared_by="Demo",page_size="A4",confirmed=True)
                    req("/api/tasks/"+id+"/submit",{"params":p})
                    row=wait(id);self.assertEqual(row["status"],"completed",str(req("/api/tasks/"+id+"/logs")))
                    self.assertEqual(len(row["outputs"]),7)
                    out=root/"outputs"/"technical-descriptions"/id
                    report=json.loads((out/"validation.json").read_text())
                    self.assertEqual(report["area_m2"],1000);self.assertEqual(report["perimeter_m"],220);self.assertEqual(report["effective_width_m"],10)
                    self.assertEqual(report["validation"]["original_vertex_count"],4);self.assertEqual(report["closure_residual_m"],0)
                    self.assertTrue((out/"technical-description.qgz").is_file())
                    self.assertTrue((out/"map-sheets.pdf").read_bytes().startswith(b"%PDF"))
                    with opener.open(base+"/api/files/"+id+"/technical-description.csv") as r:self.assertIn(b"grid_azimuth_deg",r.read())
                    with self.assertRaises(urllib.error.HTTPError):opener.open(base+"/api/files/"+id+"/access.json")
                    # A missing / wrong CRS produces a failed job rather than guessed coordinates.
                    p["project_crs"]="EPSG:4326";bad=req("/api/tasks",{"tool":"technical_description","title":"Invalid CRS","params":p})["id"]
                    self.assertEqual(wait(bad)["status"],"failed")
                    self.assertEqual(wait(bad)["outputs"],[])
                    # n8n bearer access only to tick, not user/dashboard data.
                    req("/api/tick",{},{"Authorization":"Bearer "+key["integration_token"]})
                finally:
                    (root/"stop.request").touch()
                    try:server.wait(15)
                    except subprocess.TimeoutExpired:server.kill();server.wait()
    def test_multipage_qgis_output(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);inputs=root/"inputs";inputs.mkdir()
            examples=Path(__file__).resolve().parents[1]/"examples"
            for path in examples.glob("*.geojson"):shutil.copyfile(path,inputs/path.name)
            fp=inputs/"formation.geojson";data=json.loads(fp.read_text())
            # 13 subdivisions of each side -> 52 distinct, unsimplified boundary vertices.
            r=[(500000+i/13*100,700000) for i in range(13)]+[(500100,700000+i/13*10) for i in range(13)]+[(500100-i/13*100,700010) for i in range(13)]+[(500000,700010-i/13*10) for i in range(13)]
            data["features"][0]["geometry"]["coordinates"]=[r+[r[0]]];fp.write_text(json.dumps(data))
            env=dict(os.environ,QT_QPA_PLATFORM="offscreen")
            job=root/"job.json";job.write_text(json.dumps({"roots":[str(inputs)]}))
            def worker(mode,output):
                p=subprocess.run([sys.executable,"-m","personal_agents.qgis_worker",mode,str(job),str(output)],env=env,capture_output=True,text=True,timeout=100)
                self.assertEqual(p.returncode,0,p.stdout+p.stderr)
            catalog=root/"catalog.json";worker("catalog",catalog)
            ds={x["name"]:x for x in json.loads(catalog.read_text())["datasets"]}
            params=dict(project_name="Synthetic 52-corner test",location="Synthetic",project_crs="EPSG:32651",tie_reference="Artificial control",starting_corner=3,prepared_by="Test",page_size="A4")
            job.write_text(json.dumps({"roots":[str(inputs)],"params":params,"datasets":{"polygon":ds["formation"],"centerline":ds["centerline"],"tie":ds["tie"]}}))
            out=root/"output";worker("technical_description",out)
            result=json.loads((out/"validation.json").read_text())
            self.assertEqual(result["validation"]["output_vertex_count"],52);self.assertAlmostEqual(result["area_m2"],1000);self.assertLess(result["closure_residual_m"],1e-9)
            with (out/"technical-description.csv").open(encoding="utf-8-sig") as f:self.assertEqual(len(list(csv.DictReader(f))),53)
            if shutil.which("pdfinfo"):
                for name in ("map-sheets.pdf","technical-description.pdf"):
                    info=subprocess.check_output(["pdfinfo",str(out/name)],text=True)
                    pages=next(int(line.split(":")[1]) for line in info.splitlines() if line.startswith("Pages:"))
                    self.assertEqual(pages,3)
    def test_invalid_geometry_and_catalog_scope(self):
        from personal_agents.qgis_worker import qgis_init,single_geometry
        from personal_agents.catalog import approved
        from qgis.core import QgsVectorLayer,QgsFeature,QgsGeometry,QgsWkbTypes
        app=qgis_init()
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):approved(Path(__file__).resolve().parents[1]/"examples/formation.geojson",[d])
            l=QgsVectorLayer("Polygon?crs=EPSG:32651","hole","memory");f=QgsFeature();f.setGeometry(QgsGeometry.fromWkt("POLYGON((0 0,10 0,10 10,0 10,0 0),(2 2,2 3,3 3,3 2,2 2))"));l.dataProvider().addFeatures([f])
            with self.assertRaisesRegex(ValueError,"Holes"):single_geometry(l,QgsWkbTypes.Polygon)
        # Keep app alive until test ends; no duplicate QGIS initialization in this process.
        self.__class__._qgis=app
if __name__=="__main__":unittest.main()
