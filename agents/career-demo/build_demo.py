"""Build a static, synthetic-only browser exercise using actual Python Career Agent reports."""
import argparse,json,shutil,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from personal_agents.career import run,demo_data
p=argparse.ArgumentParser();p.add_argument("--output",required=True,type=Path);p.add_argument("--as-of",default=None);args=p.parse_args()
out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
here=Path(__file__).resolve().parent
for name in ("index.html","style.css","demo.js"):shutil.copyfile(here/name,out/name)
with tempfile.TemporaryDirectory() as d:
    data={key:run({"mode":"demo","sponsorship":key,"confirmed":True},Path(d)/key,as_of=args.as_of) for key in ("prefer","explicit_only","any")}
    data["profile"]=demo_data(args.as_of)[0]
(out/"data.js").write_text("window.CAREER_DATA = "+json.dumps(data,ensure_ascii=True).replace("<","\\u003c")+";\n",encoding="utf-8")
print("Static synthetic demo:",out)
