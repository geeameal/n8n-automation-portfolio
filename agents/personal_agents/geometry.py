"""Deterministic survey-support arithmetic in a verified metric projected CRS."""
from math import atan2, degrees, hypot, fsum, isfinite

def xy(p):
    if len(p) != 2 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and isfinite(v) for v in p):
        raise ValueError("Coordinates must be finite 2D X/Y values")
    return tuple(map(float, p))

def bearing(a, b):
    x, y = b[0]-a[0], b[1]-a[1]
    distance = hypot(x,y)
    if not distance: raise ValueError("Zero-length segment or tie line")
    az = degrees(atan2(x,y)) % 360
    angle = degrees(atan2(abs(x),abs(y)))
    # DMS rounding happens only here (presentation).
    cs = round(angle*360000)
    d, rest = divmod(cs,360000)
    m, sec = divmod(rest,6000)
    quadrant = ("N" if y >= 0 else "S") + f" {d:02d}°{m:02d}′{sec/100:05.2f}″ " + ("E" if x >= 0 else "W")
    return dict(dx_m=x,dy_m=y,distance_m=distance,grid_azimuth_deg=az,quadrant_bearing=quadrant)

def traverse(ring, centerline, tie, start=1):
    r=[xy(p) for p in ring]; line=[xy(p) for p in centerline]; tie=xy(tie)
    if len(r)<4 or r[0]!=r[-1]: raise ValueError("Polygon exterior ring must be explicitly closed")
    corners=r[:-1]
    if len(set(corners))!=len(corners): raise ValueError("Repeated boundary vertices; review geometry (no automatic correction)")
    if not isinstance(start,int) or isinstance(start,bool) or not 1<=start<=len(corners): raise ValueError("Starting corner must be an existing 1-based exterior vertex")
    if len(line)<2 or any(a==b for a,b in zip(line,line[1:])): raise ValueError("Centerline must contain nonzero segments")
    corners=corners[start-1:]+corners[:start-1]
    n=len(corners)
    segments=[]
    for i,a in enumerate(corners):
        b=corners[(i+1)%n]
        segments.append(dict(from_corner=i+1,to_corner=(i+1)%n+1,from_x=a[0],from_y=a[1],to_x=b[0],to_y=b[1],**bearing(a,b)))
    origin=corners[0]; p=[(x-origin[0],y-origin[1]) for x,y in corners]
    signed=fsum(a[0]*b[1]-b[0]*a[1] for a,b in zip(p,p[1:]+p[:1]))/2
    if not signed: raise ValueError("Polygon area is zero")
    length=fsum(hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(line,line[1:]))
    area=abs(signed)
    perimeter=fsum(s["distance_m"] for s in segments)
    dx=fsum(s["dx_m"] for s in segments);dy=fsum(s["dy_m"] for s in segments)
    width=area/length
    warnings=[]
    if not 1<=width<=100: warnings.append("Unusual effective width (outside illustrative 1–100 m review range).")
    t=bearing(tie,corners[0])
    if t["distance_m"]>10000: warnings.append("Tie distance exceeds 10 km; verify control point and CRS.")
    return dict(corners=corners,segments=segments,tie=dict(from_x=tie[0],from_y=tie[1],to_x=corners[0][0],to_y=corners[0][1],**t),
      area_m2=area,perimeter_m=perimeter,centerline_length_m=length,effective_width_m=width,
      closure_dx_m=dx,closure_dy_m=dy,closure_residual_m=hypot(dx,dy),orientation="CCW" if signed>0 else "CW",
      bearing_basis="Grid bearings, clockwise from projected grid north; NOT geodetic bearings",
      closure_note="Coordinate-derived polygon closure only, not independently observed survey-traverse closure.",warnings=warnings)
