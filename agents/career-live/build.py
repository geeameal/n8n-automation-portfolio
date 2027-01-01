"""Build a dependency-free Worker ESM deployment. No external or private data in package."""
import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("--output",required=True,type=Path);args=p.parse_args()
here=Path(__file__).resolve().parent
sources=json.loads((here.parent/"personal_agents"/"career-sources.json").read_text(encoding="utf-8"))
leads=json.loads((here/"source-leads.json").read_text(encoding="utf-8"))
fixture=json.loads((here.parent/"personal_agents"/"career-fixture.json").read_text(encoding="utf-8"))
application_fixture=json.loads((here.parent/"personal_agents"/"application-fixture.json").read_text(encoding="utf-8"))
assets={name:(here/name).read_text(encoding="utf-8") for name in ("index.html","style.css","app.mjs","core.mjs","application.mjs")}
template=json.loads((here.parent/"personal_agents"/"docx-template.json").read_text(encoding="utf-8"))
assets["data.mjs"]="export const SOURCES="+json.dumps(sources,ensure_ascii=True)+";\nexport const LEADS="+json.dumps(leads,ensure_ascii=True)+";\nexport const FIXTURE="+json.dumps(fixture,ensure_ascii=True)+";\nexport const APPLICATION_FIXTURE="+json.dumps(application_fixture,ensure_ascii=True)+";\nexport const DOCX_TEMPLATE="+json.dumps(template,ensure_ascii=True)+";"
out=args.output/"server";out.mkdir(parents=True,exist_ok=True)
(out/"index.js").write_text("const ASSETS="+json.dumps(assets,ensure_ascii=True)+";\nconst SOURCE_CATALOG="+json.dumps(sources,ensure_ascii=True)+";\n"+(here/"worker.mjs").read_text(encoding="utf-8"),encoding="utf-8")
print("Worker package:",out/"index.js")
