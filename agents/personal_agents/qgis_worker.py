"""Approved QGIS-only worker; called with a JSON job file, never AI shell commands."""
import os, sys, json, csv, math, traceback
from pathlib import Path
from .catalog import approved,candidates,fingerprint,dataset_id
from .geometry import traverse

def qgis_init():
    os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
    from qgis.core import QgsApplication
    if os.environ.get("QGIS_PREFIX_PATH"): QgsApplication.setPrefixPath(os.environ["QGIS_PREFIX_PATH"],True)
    elif sys.platform.startswith("linux"): QgsApplication.setPrefixPath("/usr",True)
    app=QgsApplication([],False); app.initQgis()
    return app

def scan(roots):
    from qgis.core import QgsVectorLayer,QgsRasterLayer,QgsProviderRegistry,QgsWkbTypes,Qgis
    items=[]; errors=[]
    for file in candidates(roots):
        p=Path(file)
        try:
            if p.suffix.lower() in ('.tif','.tiff'):
                pairs=[("",QgsRasterLayer(str(p),p.stem),"raster")]
            elif p.suffix.lower()=='.gpkg':
                details=QgsProviderRegistry.instance().querySublayers(str(p))
                pairs=[(d.name(),QgsVectorLayer(d.uri(),d.name(),"ogr"),"vector") for d in details if d.type()==Qgis.LayerType.Vector]
            else: pairs=[("",QgsVectorLayer(str(p),p.stem,"ogr"),"vector")]
            for name,l,typ in pairs:
                if not l.isValid(): raise ValueError("Unreadable layer")
                e=l.extent()
                items.append(dict(id=dataset_id(p,name),path=str(p),layer=name,name=p.stem+(" / "+name if name else ""),type=typ,
                    geometry=(QgsWkbTypes.displayString(l.wkbType()) if typ=="vector" else "Raster"),
                    feature_count=l.featureCount() if typ=="vector" else None,crs=l.crs().authid(),crs_valid=l.crs().isValid(),
                    extent=[e.xMinimum(),e.yMinimum(),e.xMaximum(),e.yMaximum()],fingerprint=fingerprint(p)))
        except Exception as ex: errors.append({"file":str(p),"error":str(ex)})
    return {"datasets":items,"errors":errors}

def load_layer(entry,roots,expected="vector"):
    from qgis.core import QgsVectorLayer,QgsRasterLayer
    p=approved(entry["path"],roots)
    if entry["fingerprint"]!=fingerprint(p): raise ValueError(f"Dataset changed since catalog confirmation: {entry['name']}; rescan and reselect")
    if entry["type"]!=expected: raise ValueError("Incorrect dataset type")
    if expected=="raster": l=QgsRasterLayer(str(p),entry["name"])
    else:
        uri=str(p)+("|layername="+entry["layer"] if entry["layer"] else "")
        l=QgsVectorLayer(uri,entry["name"],"ogr")
    if not l.isValid() or not l.crs().isValid(): raise ValueError("Missing or invalid source CRS/layer")
    return l

def single_geometry(layer, expected):
    from qgis.core import QgsGeometry,QgsWkbTypes
    f=list(layer.getFeatures())
    if len(f)!=1: raise ValueError(f"{layer.name()}: exactly one feature required; select/export a single feature first")
    g=QgsGeometry(f[0].geometry())
    if g.isEmpty() or g.isMultipart() or QgsWkbTypes.flatType(g.wkbType())!=expected or QgsWkbTypes.hasZ(g.wkbType()) or QgsWkbTypes.hasM(g.wkbType()):
        raise ValueError(f"{layer.name()}: unsupported empty, multipart, curved, wrong-type or 3D geometry; review manually")
    if not g.isGeosValid(): raise ValueError(f"{layer.name()}: invalid geometry; no automatic repair")
    if expected==QgsWkbTypes.Polygon and len(g.asPolygon())!=1: raise ValueError("Holes are unsupported; review original polygon")
    return g

def transform_geometry(g,source,target,context):
    from qgis.core import QgsCoordinateTransform,QgsGeometry,Qgis
    clone=QgsGeometry(g)
    if source!=target:
        transform=QgsCoordinateTransform(source,target,context)
        transform.setBallparkTransformsAreAppropriate(False)
        transform.setAllowFallbackTransforms(False)
        if clone.transform(transform)!=Qgis.GeometryOperationResult.Success: raise ValueError("CRS transformation failed")
    return clone

def points(qpoints): return [(p.x(),p.y()) for p in qpoints]

def generate(job,out):
    from qgis.core import (QgsProject,QgsCoordinateReferenceSystem,QgsWkbTypes,QgsUnitTypes,QgsGeometry,QgsPointXY,QgsCoordinateTransform,Qgis)
    from .layouts import build_outputs
    roots=job["roots"]; p=job["params"]; ds=job["datasets"]
    project=QgsProject.instance();project.clear()
    target=QgsCoordinateReferenceSystem(p["project_crs"])
    if not target.isValid() or target.type()!=Qgis.CrsType.Projected or target.mapUnits()!=QgsUnitTypes.DistanceMeters:
        raise ValueError("Choose a valid projected metric CRS appropriate to this project")
    project.setCrs(target);ctx=project.transformContext()
    formation=load_layer(ds["polygon"],roots);road=load_layer(ds["centerline"],roots)
    original=single_geometry(formation,QgsWkbTypes.Polygon)
    fg=transform_geometry(original,formation.crs(),target,ctx)
    rg=transform_geometry(single_geometry(road,QgsWkbTypes.LineString),road.crs(),target,ctx)
    if not fg.isGeosValid() or not rg.isGeosValid(): raise ValueError("Invalid result after CRS transformation")
    tie_source_crs=""
    if "tie" in ds:
        tl=load_layer(ds["tie"],roots)
        tg=single_geometry(tl,QgsWkbTypes.Point);tie_source_crs=tl.crs().authid()
        tg=transform_geometry(tg,tl.crs(),target,ctx)
    else:
        sc=QgsCoordinateReferenceSystem(p["tie_crs"])
        if not sc.isValid(): raise ValueError("Invalid verified tie point CRS")
        tie_source_crs=sc.authid()
        tg=transform_geometry(QgsGeometry.fromPointXY(QgsPointXY(p["tie_x"],p["tie_y"])),sc,target,ctx)
    # Check geographic area of use where QGIS provides bounds.
    ll=QgsCoordinateReferenceSystem("EPSG:4326")
    wgs=transform_geometry(fg,target,ll,ctx).boundingBox()
    bounds=target.bounds()
    if not bounds.isEmpty() and not bounds.contains(wgs): raise ValueError("Footprint is outside selected CRS area of use; verify CRS")
    result=traverse(points(fg.asPolygon()[0]),points(rg.asPolyline()),(tg.asPoint().x(),tg.asPoint().y()),p["starting_corner"])
    if not math.isclose(result["area_m2"],fg.area(),rel_tol=1e-10,abs_tol=1e-6): raise ValueError("Independent QGIS area cross-check failed")
    if not math.isclose(result["perimeter_m"],fg.length(),rel_tol=1e-10,abs_tol=1e-6): raise ValueError("Independent QGIS perimeter cross-check failed")
    if not math.isclose(result["centerline_length_m"],rg.length(),rel_tol=1e-10,abs_tol=1e-6): raise ValueError("Independent QGIS road length cross-check failed")
    if result["closure_residual_m"]>1e-6: raise ValueError("Coordinate closure residual exceeds numerical tolerance")
    if not rg.difference(fg).isEmpty() and rg.difference(fg).length()>1e-6:
        result["warnings"].append("Centerline is not fully within the formation footprint; verify coverage.")
    if bounds.isEmpty(): result["warnings"].append("Selected CRS has no area-of-use bounds available; licensed reviewer must confirm applicability.")
    result.update(project=p["project_name"],location=p["location"],project_crs=target.authid(),crs_description=target.description(),
        source_crs={"polygon":formation.crs().authid(),"centerline":road.crs().authid(),"tie":tie_source_crs},
        tie_reference=p["tie_reference"],starting_corner=p["starting_corner"],prepared_by=p["prepared_by"],
        certification="DRAFT - NOT A CERTIFIED SURVEY. Licensed Geodetic Engineer verification required.",
        validation={"source_crs_valid":True,"projected_metric_crs":True,"geometry_valid":True,"single_exterior_ring":True,
          "original_vertex_count":len(original.asPolygon()[0])-1,"output_vertex_count":len(result["corners"]),
          "qgis_area_m2":fg.area(),"qgis_perimeter_m":fg.length(),"qgis_centerline_m":rg.length(),
          "tie_confirmed_by_user":True,"closure_tolerance_m":1e-6,"input_fingerprints":{k:v["fingerprint"] for k,v in ds.items()}})
    if result["validation"]["original_vertex_count"]!=len(result["corners"]): raise ValueError("Vertex count changed during transformation")
    raster=load_layer(ds["imagery"],roots,"raster") if "imagery" in ds else None
    out.mkdir(parents=True,exist_ok=False)
    (out/"validation.json").write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
    with (out/"technical-description.csv").open("w",encoding="utf-8-sig",newline="") as f:
        rows=[dict(from_corner="TIE",to_corner=1,**result["tie"])]+result["segments"]
        w=csv.DictWriter(f,fieldnames=list(rows[0]),extrasaction="ignore");w.writeheader();w.writerows(rows)
    print("Geometry validated; generating editable layers and print layouts",flush=True)
    build_outputs(project,fg,rg,tg,result,p,out,raster)
    # Recheck source files. A changed input invalidates this job, without deleting evidence.
    for entry in ds.values():
        if fingerprint(approved(entry["path"],roots))!=entry["fingerprint"]: raise ValueError("Input changed during generation; review and rerun")
    print("Finished",flush=True)

def main():
    if len(sys.argv)!=4 or sys.argv[1] not in ("catalog","technical_description"): raise SystemExit("Usage: worker catalog|technical_description job.json result-path")
    mode=sys.argv[1];job=json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"));out=Path(sys.argv[3]);app=qgis_init()
    try:
        if mode=="catalog": out.write_text(json.dumps(scan(job["roots"]),ensure_ascii=False),encoding="utf-8")
        else: generate(job,out)
    except Exception:
        traceback.print_exc();return 1
    finally:
        from qgis.core import QgsProject
        QgsProject.instance().clear()
        # Local QGIS providers can be destroyed during interpreter shutdown; explicit clear.
    return 0
if __name__=="__main__": sys.exit(main())
