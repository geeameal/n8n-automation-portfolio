"""Editable projected layers and QGIS print layouts. No external imagery requests."""
from math import log10, floor
from pathlib import Path
import zipfile
from qgis.core import (
    QgsVectorLayer,QgsFeature,QgsField,QgsGeometry,QgsPointXY,QgsVectorFileWriter,QgsFillSymbol,QgsLineSymbol,
    QgsMarkerSymbol,QgsPalLayerSettings,QgsTextFormat,QgsTextBufferSettings,QgsVectorLayerSimpleLabeling,
    QgsPrintLayout,QgsLayoutItemPage,QgsLayoutItemLabel,QgsLayoutItemMap,QgsLayoutItemScaleBar,
    QgsLayoutItemLegend,QgsLayoutExporter,QgsLayoutPoint,QgsLayoutSize,QgsRectangle,QgsUnitTypes,Qgis)
from qgis.PyQt.QtCore import QVariant,Qt
from qgis.PyQt.QtGui import QFont,QColor

def memory(name, typ, crs, fields, features):
    layer=QgsVectorLayer(typ+"?crs="+crs.authid(),name,"memory")
    prov=layer.dataProvider();prov.addAttributes([QgsField(n,t) for n,t in fields]);layer.updateFields()
    fs=[]
    for geom,attrs in features:
        f=QgsFeature(layer.fields());f.setGeometry(geom);f.setAttributes(attrs);fs.append(f)
    if not prov.addFeatures(fs)[0]: raise RuntimeError("Failed writing memory features")
    layer.updateExtents();return layer

def persistent(project,layer,path,name):
    o=QgsVectorFileWriter.SaveVectorOptions();o.driverName="GPKG";o.layerName=name
    if path.exists(): o.actionOnExistingFile=QgsVectorFileWriter.CreateOrOverwriteLayer
    r=QgsVectorFileWriter.writeAsVectorFormatV3(layer,str(path),project.transformContext(),o)
    if r[0]!=QgsVectorFileWriter.NoError: raise RuntimeError("GeoPackage export failed: "+str(r))
    v=QgsVectorLayer(str(path)+"|layername="+name,layer.name(),"ogr")
    if not v.isValid(): raise RuntimeError("Cannot reopen exported GeoPackage layer")
    project.addMapLayer(v);return v

def points_geom(coords):
    return QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in coords])

def label_vertices(layer):
    settings=QgsPalLayerSettings();settings.fieldName="corner";settings.enabled=True
    fmt=QgsTextFormat();fmt.setFont(QFont("Arial",9));fmt.setSize(9);fmt.setColor(QColor("#1b263b"))
    buf=QgsTextBufferSettings();buf.setEnabled(True);buf.setSize(.9);buf.setColor(QColor("#ffffff"));fmt.setBuffer(buf)
    settings.setFormat(fmt);layer.setLabeling(QgsVectorLayerSimpleLabeling(settings));layer.setLabelsEnabled(True)
    layer.renderer().setSymbol(QgsMarkerSymbol.createSimple({"name":"circle","color":"#f5a623","outline_color":"#1b263b","size":"2.0"}))

def text(layout,page,x,y,w,h,s,size=9,bold=False,color="#182538",mono=False):
    item=QgsLayoutItemLabel(layout);item.setText(str(s));item.setMargin(0)
    font=QFont("Courier New" if mono else "Arial",size);font.setBold(bold);item.setFont(font);item.setFontColor(QColor(color));item.setVAlign(Qt.AlignTop)
    layout.addLayoutItem(item);item.attemptResize(QgsLayoutSize(w,h));item.attemptMove(QgsLayoutPoint(x,y),False,False,page)
    return item

def rect_for(coords,minspan=20,padding=.65):
    xs,ys=zip(*coords);r=QgsRectangle(min(xs),min(ys),max(xs),max(ys))
    dx=max(r.width(),minspan);dy=max(r.height(),minspan);cx=(min(xs)+max(xs))/2;cy=(min(ys)+max(ys))/2
    return QgsRectangle(cx-dx*padding,cy-dy*padding,cx+dx*padding,cy+dy*padding)

def nice_interval(span):
    v=max(span/5,1);b=10**floor(log10(v));return min((b,2*b,5*b,10*b),key=lambda x:abs(x-v))

def mapitem(layout,page,x,y,w,h,layers,extent,crs,grid=False):
    m=QgsLayoutItemMap(layout);layout.addLayoutItem(m);m.attemptResize(QgsLayoutSize(w,h));m.attemptMove(QgsLayoutPoint(x,y),False,False,page)
    m.setCrs(crs);m.setLayers(layers);m.setKeepLayerSet(True);m.setKeepLayerStyles(True);m.zoomToExtent(extent);m.setMapRotation(0)
    m.setFrameEnabled(True);m.setFrameStrokeColor(QColor("#637185"))
    if grid:
        g=m.grid();step=nice_interval(max(m.extent().width(),m.extent().height()));g.setIntervalX(step);g.setIntervalY(step)
        g.setStyle(g.Solid);g.setAnnotationEnabled(True);g.setAnnotationFormat(g.Decimal);g.setAnnotationPrecision(0)
        g.setAnnotationFont(QFont("Arial",6));g.setEnabled(True)
        # Keep lines unobtrusive so imagery and corners remain legible.
        g.setLineSymbol(QgsLineSymbol.createSimple({"line_color":"145,153,164,100","line_width":"0.12","line_style":"dot"}))
    return m

def scale(layout,page,m,x,y):
    s=QgsLayoutItemScaleBar(layout);s.setStyle("Single Box");s.setLinkedMap(m);s.setUnits(QgsUnitTypes.DistanceMeters)
    s.setUnitsPerSegment(nice_interval(m.extent().width()/3));s.setNumberOfSegments(2);s.setNumberOfSegmentsLeft(0);s.setUnitLabel("m")
    s.setFont(QFont("Arial",7));layout.addLayoutItem(s);s.attemptMove(QgsLayoutPoint(x,y),False,False,page)
    return s

def legend(layout,page,x,y,layers):
    l=QgsLayoutItemLegend(layout);l.setTitle("Legend");l.setAutoUpdateModel(False)
    tree=l.model().rootGroup();tree.removeAllChildren()
    for v in layers: tree.addLayer(v)
    l.setStyleFont(l.Title,QFont("Arial",8));l.setStyleFont(l.SymbolLabel,QFont("Arial",7))
    layout.addLayoutItem(l);l.attemptMove(QgsLayoutPoint(x,y),False,False,page);l.adjustBoxSize()
    return l

def page(layout,number,size):
    if number==0: p=layout.pageCollection().page(0)
    else: p=QgsLayoutItemPage(layout);layout.pageCollection().addPage(p)
    p.setPageSize(size,QgsLayoutItemPage.Landscape)
def register_layout(project,name):
    layout=QgsPrintLayout(project);layout.initializeDefaults();layout.setName(name);project.layoutManager().addLayout(layout);return layout
def export(layout,path):
    settings=QgsLayoutExporter.PdfExportSettings();settings.dpi=180;settings.forceVectorOutput=False
    if QgsLayoutExporter(layout).exportToPdf(str(path),settings)!=QgsLayoutExporter.Success: raise RuntimeError("PDF export failed: "+str(path))

def table_rows(result):
    return [{"from_corner":"TIE","to_corner":1,**result["tie"]}]+result["segments"]

def render_table(layout,i,x,y,w,rows,full=False):
    if full:
        headers=("From","To","Grid quadrant bearing","Grid azimuth °","Distance m","To E (m)","To N (m)")
        widths=[.09,.07,.26,.16,.14,.14,.14]
    else:
        headers=("From","To","Grid bearing","Dist. m")
        widths=[.14,.12,.47,.27]
    rowh=5
    def cells(values,yy,header=False):
        cur=x
        for value,frac in zip(values,widths):
            ww=w*frac
            text(layout,i,cur,yy,ww-1,rowh,value,8,header, "#50627a" if header else "#182538")
            cur+=ww
    cells(headers,y,True)
    for j,s in enumerate(rows):
        vals=[s["from_corner"],s["to_corner"],s["quadrant_bearing"]]
        if full: vals += [f"{s['grid_azimuth_deg']:.6f}",f"{s['distance_m']:.3f}",f"{s['to_x']:.3f}",f"{s['to_y']:.3f}"]
        else: vals += [f"{s['distance_m']:.3f}"]
        cells(vals,y+(j+1)*rowh)
def header(layout,i,w,h,result,kind,sheet,total):
    text(layout,i,9,7,w-18,9,result["project"],17,True)
    text(layout,i,9,17,w-18,6,f"{kind}  |  {result['location']}  |  Sheet {sheet}/{total}",10,True,"#355c7d")
    text(layout,i,9,24,w-18,6,f"CRS: {result['project_crs']} · {result['crs_description']}  |  GRID north / bearings / metres",8)
    text(layout,i,9,30,w-18,6,f"Area {result['area_m2']:,.3f} m²   |   Perimeter {result['perimeter_m']:,.3f} m   |   Centerline {result['centerline_length_m']:,.3f} m   |   Effective width {result['effective_width_m']:,.3f} m",9,True)
    text(layout,i,9,h-25,w*.48,7,"Prepared by: "+result["prepared_by"],9,True)
    text(layout,i,w*.51,h-25,w*.47-7,7,"Licensed Geodetic Engineer verification: __________________",9,True)
    text(layout,i,9,h-17,w-18,6,"DRAFT — NOT A CERTIFIED SURVEY. Verify control, datum, grid/geodetic conversion and field observations.",9,True,"#a04421")
    text(layout,i,9,h-10,w-18,5,f"Control: {result['tie_reference']}  |  Source CRS: {result['source_crs']['tie']}  |  Start: original vertex {result['starting_corner']}  |  Coordinate closure: {result['closure_residual_m']:.9f} m",7)
def build_outputs(project,fg,rg,tg,result,p,out,raster):
    crs=project.crs();gpkg=out/"layers.gpkg";corners=result["corners"]
    poly=persistent(project,memory("Formation footprint","Polygon",crs,[("project",QVariant.String)],[(fg,[p["project_name"]])]),gpkg,"formation")
    poly.renderer().setSymbol(QgsFillSymbol.createSimple({"color":"41,104,143,55","outline_color":"#21618c","outline_width":"0.45"}))
    road=persistent(project,memory("Road centerline","LineString",crs,[("project",QVariant.String)],[(rg,[p["project_name"]])]),gpkg,"centerline")
    road.renderer().setSymbol(QgsLineSymbol.createSimple({"line_color":"#145f39","line_width":"0.4","line_style":"dash"}))
    vertex=persistent(project,memory("Numbered corners","Point",crs,[("corner",QVariant.Int),("easting",QVariant.Double),("northing",QVariant.Double)],
      [(QgsGeometry.fromPointXY(QgsPointXY(*xy)),[j+1,*xy]) for j,xy in enumerate(corners)]),gpkg,"corners");label_vertices(vertex)
    end=corners[0];start=(tg.asPoint().x(),tg.asPoint().y())
    tie=persistent(project,memory("Tie line","LineString",crs,[("reference",QVariant.String)],[(points_geom([start,end]),[result["tie_reference"]])]),gpkg,"tie_line")
    tie.renderer().setSymbol(QgsLineSymbol.createSimple({"line_color":"#9c2f46","line_width":"0.45","line_style":"dash"}))
    control=persistent(project,memory("Verified control (user supplied)","Point",crs,[("reference",QVariant.String)],[(tg,[result["tie_reference"]])]),gpkg,"tie_point")
    control.renderer().setSymbol(QgsMarkerSymbol.createSimple({"name":"triangle","color":"#9c2f46","size":"3"}))
    if raster: project.addMapLayer(raster)
    base=[control,tie,road,poly]+([raster] if raster else [])
    all_layers=[vertex]+base
    whole=rect_for(corners+[start]);project.viewSettings().setDefaultViewExtent(__import__("qgis.core",fromlist=["QgsReferencedRectangle"]).QgsReferencedRectangle(whole,crs))
    size=p["page_size"];w,h=(297,210) if size=="A4" else (420,297)
    # Legible fixed-height tables: map pages can exceed the reference five sheets.
    rows=table_rows(result);per_page=24 if size=="A4" else 40
    chunks=[rows[j:j+per_page] for j in range(0,len(rows),per_page)]
    map_layout=register_layout(project,"Technical description map sheets")
    td_layout=register_layout(project,"Technical description tables")
    for i,chunk in enumerate(chunks):
        page(map_layout,i,size);page(td_layout,i,size)
        header(map_layout,i,w,h,result,"Boundary detail + overview",i+1,len(chunks))
        header(td_layout,i,w,h,result,"Technical description table",i+1,len(chunks))
        selected=sorted({int(s[k]) for s in chunk for k in ("from_corner","to_corner") if s[k]!="TIE"})
        coords=[corners[j-1] for j in selected]
        if any(s["from_corner"]=="TIE" for s in chunk): coords.append(start)
        # Separate editable sheet layer allows only relevant corner labels.
        sheet=QgsVectorLayer(str(gpkg)+"|layername=corners",f"Corners sheet {i+1}","ogr")
        sheet.setSubsetString('"corner" IN ('+','.join(map(str,selected))+')');label_vertices(sheet);project.addMapLayer(sheet,False)
        mw=w*.54;mh=h-110
        detail=mapitem(map_layout,i,12,40,mw-22,mh,[sheet]+base,rect_for(coords,padding=.85 if p.get("layout_preference")=="context" else .65),crs,True)
        text(map_layout,i,13,43,40,9,"↑ GRID N",9,True)
        scale(map_layout,i,detail,17,40+mh-15)
        # Overview inset and legend below detail map, above footer.
        oy=40+mh+11
        ovw=(mw-22)*.48
        overview=mapitem(map_layout,i,12,oy,ovw,23,base,whole,crs,False)
        text(map_layout,i,12,oy-5,ovw,5,"Overview (full formation + tie)",7,True)
        # Compact legend, using the actual named color/line keys.
        text(map_layout,i,17+ovw,oy,mw-ovw-22,5,"LEGEND",8,True)
        for j,(label,color) in enumerate([("■ Formation footprint","#21618c"),("━ Road centerline","#145f39"),("● Numbered corner","#b57716"),("▲ Tie line / control","#9c2f46")]):
            text(map_layout,i,17+ovw,oy+5+j*4,mw-ovw-22,4,label,7,False,color)
        tx=mw+4;tw=w-tx-8
        render_table(map_layout,i,tx,40,tw,chunk)
        text(map_layout,i,tx,h-42,tw,9,"Grid bearings only. All corners listed in CSV and table sheets; dense labels may need manual review.",7)
        render_table(td_layout,i,10,42,w-20,chunk,True)
        text(td_layout,i,10,h-42,w-20,9,"Coordinates and distances are planar in the selected projected CRS. Geodetic bearings are not computed. Verify survey control independently.",8)
    export(map_layout,out/"map-sheets.pdf");export(td_layout,out/"technical-description.pdf")
    project.setFilePathStorage(Qgis.FilePathType.Relative)
    project.setFileName(str(out/"technical-description.qgz"))
    if not project.write(): raise RuntimeError("QGIS project write failed")
    project.clear()
    import sqlite3
    with sqlite3.connect(gpkg) as db:
        if db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] != 0: raise RuntimeError("GeoPackage WAL checkpoint busy")
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok": raise RuntimeError("GeoPackage integrity check failed")
    with zipfile.ZipFile(out/"project-bundle.zip","w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()):
            if f.name!="project-bundle.zip" and f.is_file() and not f.name.endswith(("-wal","-shm")): z.write(f,f.name)
