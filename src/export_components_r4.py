#!/usr/bin/env python3
"""3D 施工組件匯出：法線/winding 修正、標線/停車/設施跟隨道路表面高程、
設施獨立 ID node、300m 真幾何裁切與孔洞保留。
相依：shapely, mapbox-earcut, numpy。單位公尺，GLB Y-up，X=東 Z=-北。
高程為 layer 淨空估算（低可信度，非實測）。
用法：python src/export_components_r4.py --scene examples/scene.json \
  --markings examples/road_markings.json \
  --facilities examples/traffic_facilities.json --out-dir examples/components
"""
import argparse, json, math, os, pathlib, struct, collections
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
ROOT = pathlib.Path(__file__).resolve().parents[1]
import numpy as np
from shapely.geometry import Polygon, MultiPolygon, Point, LineString, box, mapping
from shapely.ops import unary_union
import mapbox_earcut as earcut

R_BUILD = 300.0  # 預設施工半徑，可由 --radius 覆寫
S = None; LAT0 = LON0 = 0.0  # 由 main() 依 --scene 設定，import 時不讀檔
ELEV = {-1: -5.5, 0: 0.0, 1: 5.5, 2: 11.0}
THICK = {'pavement': 0.20, 'medians': 0.15, 'sidewalks': 0.12,
         'markings': 0.02, 'facilities': None, 'parking_estimated': 0.02}

def wgs(p, origin=None):
    lat0, lon0 = origin if origin else (LAT0, LON0)
    return [round(lon0 + p[0]/(111320*math.cos(math.radians(lat0))), 7),
            round(lat0 + p[1]/110540, 7)]

def polys(geom):
    if geom.is_empty: return []
    if isinstance(geom, Polygon): return [geom]
    if isinstance(geom, MultiPolygon): return list(geom.geoms)
    return [g for g in getattr(geom, 'geoms', []) if isinstance(g, Polygon) and not g.is_empty]

def clip(geom, radius=None):
    r = R_BUILD if radius is None else radius
    return polys(geom.intersection(Point(0, 0).buffer(r, quad_segs=256)))

def feat(poly, props, origin=None):
    rings = [[wgs(p, origin) for p in poly.exterior.coords]] + \
            [[wgs(p, origin) for p in r.coords] for r in poly.interiors]
    return {"type": "Feature",
            "geometry": {"type": "Polygon", "coordinates": rings},
            "properties": props}

def local(poly, props):
    return {"polygon_m": [list(p) for p in poly.exterior.coords],
            "holes_m": [[list(p) for p in r.coords] for r in poly.interiors],
            "properties": props}

# 每組件 items: (Polygon, base_elev_m, thickness_m, props)
def collect(scene=None, markings=None, facilities=None, out_dir=None, radius=None):
    scene = S if scene is None else scene
    radius = R_BUILD if radius is None else radius
    comp = collections.defaultdict(list)
    stats = {}
    surface_index = []  # (Polygon, layer, top_elev_m, kind) 供標線/停車/設施跟隨表面高程
    def surface_base(pt):
        containing = [(lay, top, kind) for g, lay, top, kind in surface_index if g.contains(pt) or g.touches(pt)]
        if containing:
            ground = [c for c in containing if c[0] == 0]
            lay, top, kind = ground[0] if ground else max(containing, key=lambda c: c[0])
            return top, lay, f"跟隨{kind}表面高程 layer={lay}（估算，低可信度）"
        best = None
        for g, lay, top, kind in surface_index:
            d = g.distance(pt)
            if best is None or d < best[0]: best = (d, lay, top, kind)
        if best and best[0] <= 20.0:
            return best[2], best[1], f"最近{best[3]}表面高程 layer={best[1]} 距{best[0]:.2f}m（估算，低可信度）"
        return 0.0, 0, "無鄰近路面，地面0m（估算）"
    # 路面/人行道（保留孔洞、依 layer 高程）
    for key, name in [('pavement_surfaces', 'pavement'),
                      ('sidewalk_surfaces', 'sidewalks'),
                      ('footway_surfaces', 'sidewalks')]:
        for surf in scene.get(key, []):
            layer = surf['layer']
            for rings in surf['polygons']:
                if len(rings[0]) < 3: continue
                g = Polygon(rings[0], holes=[r for r in rings[1:] if len(r) >= 3])
                if not g.is_valid: g = g.buffer(0)
                for p in clip(g, radius):
                    if p.area < 1e-6: continue
                    surface_index.append((p, layer, ELEV.get(layer, 0.0)+THICK[name], name))
                    comp[name].append((p, ELEV.get(layer, 0.0), THICK[name],
                        {"component": name, "layer": layer,
                         "base_elevation_m": ELEV.get(layer, 0.0),
                         "elevation_source": "layer淨空估算（低可信度，非實測）",
                         "holes": len(p.interiors)}))
    # 分隔帶
    for b in scene.get('median_bands', []):
        if not b.get('polygon') or len(b['polygon']) < 3: continue
        layer = int(b.get('layer', 0) or 0)
        g = Polygon(b['polygon'])
        if not g.is_valid: g = g.buffer(0)
        for p in clip(g, radius):
            if p.area < 1e-6: continue
            comp['medians'].append((p, ELEV[layer], THICK['medians'],
                {"component": "medians", "id": b['id'], "name": b['name'],
                 "width_m": b['width_m'], "layer": layer,
                 "base_elevation_m": ELEV[layer],
                 "elevation_source": "layer淨空估算（低可信度，非實測）"}))
    # 標線：polygon + polyline 緩衝
    mk = (markings or {}).get('markings', []) if isinstance(markings, dict) else (markings or [])
    for m in mk:
        g = m.get('geometry', {}); pts = g.get('local_m') or []
        if g.get('kind') == 'polygon' and len(pts) >= 3:
            geom = Polygon(pts)
        elif g.get('kind') == 'polyline' and len(pts) >= 2:
            geom = LineString(pts).buffer(max((m.get('width_m') or 0.15)/2, 0.05))
        else:
            continue
        if not geom.is_valid: geom = geom.buffer(0)
        for p in clip(geom, radius):
            if p.area < 1e-6: continue
            base, lay, src = surface_base(p.centroid)
            comp['markings'].append((p, base, THICK['markings'],
                {"component": "markings", "id": m.get('id'),
                 "type": m.get('component_id'), "scenario": m.get('scenario'),
                 "layer": lay, "base_elevation_m": base, "elevation_source": src}))
    # 設施全數（依輸入，不固定件數）：polygon / point->圓盤 / polyline->緩衝
    fac = (facilities or {}).get('facilities', []) if isinstance(facilities, dict) else (facilities or [])
    fac_count = collections.Counter()
    for f in fac:
        g = f.get('geometry', {}); pts = g.get('local_m') or []
        dim = f.get('dimensions', {})
        h = float(f.get('height_m') or dim.get('height_m') or 0.15)
        if g.get('kind') == 'polygon' and len(pts) >= 3:
            geom = Polygon(pts)
        elif g.get('kind') == 'point':
            r = float(dim.get('diameter_m') or dim.get('pole_diameter_m') or 0.2)/2
            geom = Point(f['position_m']).buffer(r, quad_segs=16)
        elif g.get('kind') == 'polyline' and len(pts) >= 2:
            geom = LineString(pts).buffer(0.05)  # 護欄厚度0.1m估算
        else:
            continue
        if not geom.is_valid: geom = geom.buffer(0)
        got = clip(geom, radius)
        if got: fac_count[f['type']] += 1
        for p in got:
            if p.area < 1e-9: continue
            base, lay, src = surface_base(p.centroid)
            comp['facilities'].append((p, base, h,
                {"component": "facilities", "id": f['id'], "type": f['type'],
                 "scenario": f['scenario'], "height_m": h, "layer": lay,
                 "base_elevation_m": base, "elevation_source": src,
                 "position_m": f.get('position_m'), "dimensions": dim,
                 "params": {k: f.get(k) for k in ('material','collision','editable_params') if f.get(k) is not None}}))
    stats['facilities_exported'] = dict(fac_count)
    stats['facilities_total'] = len(fac)
    # 推算停車：施工範圍內才進施工組件，範圍外分開標擷取區
    inside, outside = [], []
    for i, pk in enumerate(scene.get('parking_points', [])):
        (inside if math.hypot(*pk['pos']) <= radius else outside).append((i, pk))
    for i, pk in inside:
        a = math.radians(pk['angle_deg']); dx, dy = math.cos(a)*2.5, math.sin(a)*2.5
        nx, ny = -math.sin(a)*1.0, math.cos(a)*1.0
        x, y = pk['pos']
        rect = Polygon([[x-dx-nx, y-dy-ny], [x+dx-nx, y+dy-ny],
                        [x+dx+nx, y+dy+ny], [x-dx+nx, y-dy+ny]])
        for p in clip(rect, radius):
            if p.area < 1e-6: continue
            base, lay, src = surface_base(p.centroid)
            comp['parking_estimated'].append((p, base, THICK['parking_estimated'],
                {"component": "parking_estimated", "id": f"PK-EST-{i}",
                 "estimated": True, "kind": "推算停車位置（非真實停車格）",
                 "road_osm_id": pk['road_osm_id'], "range": f"construction_{radius:g}m",
                 "layer": lay, "base_elevation_m": base, "elevation_source": src}))
    stats['parking_inside_300m'] = len(inside)
    stats['parking_outside_capture_only'] = len(outside)
    if out_dir is not None:
        pathlib.Path(out_dir).mkdir(parents=True, exist_ok=True)
        json.dump([{"id": f"PK-EST-{i}", "pos_m": pk['pos'], "angle_deg": pk['angle_deg'],
                    "estimated": True, "kind": "推算停車位置（非真實停車格）",
                    "range": f"capture_only_outside_{radius:g}m", "road_osm_id": pk['road_osm_id']}
                   for i, pk in outside],
                  open(pathlib.Path(out_dir) / 'parking_capture_only.json', 'w', encoding='utf-8'), ensure_ascii=False)
    return comp, stats

def boundary_nodes(scene=None, radius=None):
    scene = S if scene is None else scene
    radius = R_BUILD if radius is None else radius
    """道路中心線與施工邊界圓(r=300)真實交點（解析解）。"""
    out = []
    for r in scene.get('roads', []):
        pts = r['centerline']
        for j in range(len(pts)-1):
            (x1, y1), (x2, y2) = pts[j], pts[j+1]
            dx, dy = x2-x1, y2-y1
            A = dx*dx+dy*dy
            if A == 0: continue
            B = 2*(x1*dx+y1*dy); C = x1*x1+y1*y1-radius**2
            disc = B*B-4*A*C
            if disc < 0: continue
            for sgn in (1, -1):
                t = (-B+sgn*math.sqrt(disc))/(2*A)
                if 0 <= t <= 1:
                    x, y = x1+t*dx, y1+t*dy
                    out.append({"boundary_node_id": f"BNR4-{r['osm_id']}-{len(out)}",
                        "road_osm_id": r['osm_id'], "road_name": r['name'],
                        "layer": r['layer'], "oneway": r['oneway'],
                        "pos_m": [round(x, 3), round(y, 3)],
                        "dist_from_origin_m": round(math.hypot(x, y), 4),
                        "segment_index": j, "t": round(t, 6),
                        "neighbor_interface": "鄰區以 road_osm_id+pos_m 對接，座標原點/投影須一致"})
    # 去重（相鄰段共用端點）
    seen, ded = set(), []
    for n in out:
        k = (n['road_osm_id'], tuple(n['pos_m']))
        if k in seen: continue
        seen.add(k); ded.append(n)
    return ded

def triangulate_holes(poly):
    rings = [list(poly.exterior.coords)] + [list(r.coords) for r in poly.interiors]
    verts, ends = [], []
    for ring in rings:
        r = ring[:-1] if len(ring) > 1 and ring[0] == ring[-1] else ring
        verts += r; ends.append(len(verts))
    if len(verts) < 3: return [], []
    arr = np.array(verts, dtype=np.float64).reshape(-1, 2)
    idx = earcut.triangulate_float64(arr, np.array(ends, dtype=np.uint32))
    return verts, [tuple(idx[i:i+3]) for i in range(0, len(idx), 3)]

COLORS = {'pavement':[0.29,0.29,0.32,1],'sidewalks':[0.72,0.69,0.64,1],
 'medians':[0.25,0.48,0.23,1],'markings':[0.96,0.96,0.96,1],
 'parking_estimated':[0.23,0.43,0.65,1],'facilities':[0.85,0.47,0.02,1]}

def build_mesh(items, union=True, cleanup=False):
    """封閉網格（頂+底+側牆），平面法線，winding 一致性驗證。
    座標 X=東 Y=高 Z=-北。頂面三角依 xy signed area 正規化確保法線朝上。"""
    from shapely.ops import orient
    if union:
        if cleanup in ('markings', 'sidewalks'):
            # 座標吸附至格網，消除 float32 下退化細長三角的頂面翻轉
            from shapely import set_precision
            grid = 0.0001 if cleanup == 'markings' else 0.001
            snapped = []
            for poly, base, thick, props in items:
                if cleanup == 'markings':
                    # 個別收縮 3mm 分離僅在角點相切的標線，避免非流形捏合邊
                    poly = poly.buffer(-0.003, join_style=2)
                for q in polys(set_precision(poly, grid)):
                    snapped.append((q, base, thick, props))
            items = snapped
        groups = collections.defaultdict(list)
        for poly, base, thick, props in items:
            groups[(base, thick)].append(poly)
        mesh_items = []
        for (base, thick), gs in groups.items():
            u = unary_union(gs)
            if cleanup == 'markings':  # 簡化去除共線退化三角（面積影響 <0.1%）
                u = u.simplify(0.005, preserve_topology=True)
            elif cleanup == 'sidewalks':  # 孔洞頂點落在外環邊上(T接)：收縮-膨脹2cm分離
                u = u.buffer(-0.02, join_style=2).buffer(0.02, join_style=2)
            for p in polys(u):
                if p.area >= 1e-9: mesh_items.append((p, base, thick))
    else:
        mesh_items = [(p, b, t) for p, b, t, _ in items]
    pos, nor, idx = [], [], []
    top_area = shape_area = 0.0; holes = 0
    top_up = top_total = bot_down = bot_total = 0
    def tri(p1, p2, p3, kind):
        nonlocal top_up, top_total, bot_down, bot_total
        # 先量化至 GLB float32 再算 法線，避免退化細長三角在 float32 下 winding 翻轉
        p1, p2, p3 = [struct.unpack('<3f', struct.pack('<3f', *p)) for p in (p1, p2, p3)]
        ux,uy,uz = p2[0]-p1[0], p2[1]-p1[1], p2[2]-p1[2]
        vx,vy,vz = p3[0]-p1[0], p3[1]-p1[1], p3[2]-p1[2]
        nx,ny,nz = uy*vz-uz*vy, uz*vx-ux*vz, ux*vy-uy*vx
        L = math.sqrt(nx*nx+ny*ny+nz*nz)
        if L == 0: return
        nx,ny,nz = nx/L, ny/L, nz/L
        if kind == 'top' and abs(ny) >= 2e-7:  # 共線退化三角面積≈0，不計法線
            top_total += 1; top_up += 1 if ny > 0 else 0
        elif kind == 'bottom' and abs(ny) >= 2e-7:
            bot_total += 1; bot_down += 1 if ny < 0 else 0
        base_i = len(pos)//3
        for p in (p1, p2, p3):
            pos.extend(p); nor.extend([nx, ny, nz])
        idx.extend([base_i, base_i+1, base_i+2])
    def drop_collinear(ring):
        cs = list(ring.coords)[:-1]; out = []
        for i, p in enumerate(cs):
            a, b = cs[i-1], cs[(i+1) % len(cs)]
            cross = (p[0]-a[0])*(b[1]-p[1]) - (p[1]-a[1])*(b[0]-p[0])
            if abs(cross) > 1e-7: out.append(p)
        return out if len(out) >= 3 else cs
    for poly, base, thick in mesh_items:
        poly_o = orient(poly, sign=1.0)  # 外環 CCW、孔 CW
        poly_o = Polygon(drop_collinear(poly_o.exterior),
                         holes=[drop_collinear(r) for r in poly_o.interiors])
        if not poly_o.is_valid: poly_o = orient(poly, sign=1.0)
        holes += len(poly_o.interiors); shape_area += poly_o.area
        verts, tris = triangulate_holes(poly_o)
        for a, b, c in tris:
            (x1,y1),(x2,y2),(x3,y3) = verts[a], verts[b], verts[c]
            signed = (x2-x1)*(y3-y1)-(x3-x1)*(y2-y1)
            top_area += abs(signed)/2
            if signed < 0:  # 正規化為 CCW，頂面法線朝上(+Y)
                (x2,y2),(x3,y3) = (x3,y3),(x2,y2)
            tri((x1,base+thick,-y1),(x2,base+thick,-y2),(x3,base+thick,-y3),'top')
            tri((x1,base,-y1),(x3,base,-y3),(x2,base,-y2),'bottom')
        for ring in [poly_o.exterior] + list(poly_o.interiors):
            cs = list(ring.coords)
            for j in range(len(cs)-1):
                (x1,y1),(x2,y2) = cs[j], cs[j+1]
                if (x1,y1) == (x2,y2): continue
                A=(x1,base,-y1); B=(x2,base,-y2); C=(x2,base+thick,-y2); D=(x1,base+thick,-y1)
                tri(A,B,C,'side'); tri(A,C,D,'side')
    # winding/流形驗證（以座標為頂點鍵）
    def key(i): return struct.unpack('<3f', struct.pack('<3f', *pos[i*3:i*3+3]))  # 以 GLB float32 實際值驗證
    directed = collections.Counter(); undirected = collections.Counter()
    volume = 0.0
    for i in range(0, len(idx), 3):
        ks = [key(idx[i]), key(idx[i+1]), key(idx[i+2])]
        for u, v in [(ks[0],ks[1]),(ks[1],ks[2]),(ks[2],ks[0])]:
            directed[(u,v)] += 1; undirected[tuple(sorted((u,v)))] += 1
        (ax,ay,az),(bx,by,bz),(cx,cy,cz) = ks
        volume += (ax*(by*cz-bz*cy)-ay*(bx*cz-bz*cx)+az*(bx*cy-by*cx))/6
    winding_bad = sum(1 for (u,v),c in directed.items() if directed.get((v,u),0) != c)
    verify = {"triangles": len(idx)//3, "vertices": len(pos)//3,
        "holes_preserved": holes, "shape_area_m2": round(shape_area,2),
        "top_triangulated_area_m2": round(top_area,2),
        "area_diff_pct": round(abs(top_area-shape_area)/shape_area*100,4) if shape_area else None,
        "nonmanifold_edges": sum(1 for c in undirected.values() if c != 2),
        "winding_inconsistent_directed_edges": winding_bad,
        "top_faces_normal_up": f"{top_up}/{top_total}",
        "bottom_faces_normal_down": f"{bot_down}/{bot_total}",
        "signed_volume_m3": round(volume,2),
        "y_range_m": [round(min(pos[1::3]),3), round(max(pos[1::3]),3)] if pos else None}
    return pos, nor, idx, verify

def build_glb(comp, path):
    bin_data = bytearray(); views=[]; accessors=[]; meshes=[]; nodes=[]; materials=[]
    verify = {}
    def add_view(data, target):
        off=len(bin_data); bin_data.extend(data)
        while len(bin_data)%4: bin_data.append(0)
        views.append({"buffer":0,"byteOffset":off,"byteLength":len(data),"target":target})
        return len(views)-1
    def add_material(name):
        materials.append({"name":name,"pbrMetallicRoughness":{
            "baseColorFactor":COLORS.get(name,COLORS['facilities']),
            "metallicFactor":0.0,"roughnessFactor":0.9},"doubleSided":False})
        return len(materials)-1
    def add_mesh(name, items, union=True, cleanup=False, extras=None):
        pos, nor, idx, ver = build_mesh(items, union=union, cleanup=cleanup)
        if not idx: return None
        pv=add_view(struct.pack('<%df'%len(pos),*pos),34962)
        nv=add_view(struct.pack('<%df'%len(nor),*nor),34962)
        iv=add_view(struct.pack('<%dI'%len(idx),*idx),34963)
        xs,ys,zs=pos[0::3],pos[1::3],pos[2::3]
        accessors.append({"bufferView":pv,"componentType":5126,"count":len(pos)//3,
            "type":"VEC3","min":[min(xs),min(ys),min(zs)],"max":[max(xs),max(ys),max(zs)]})
        accessors.append({"bufferView":nv,"componentType":5126,"count":len(nor)//3,"type":"VEC3"})
        accessors.append({"bufferView":iv,"componentType":5125,"count":len(idx),"type":"SCALAR"})
        meshes.append({"name":name,"primitives":[{"attributes":{
            "POSITION":len(accessors)-3,"NORMAL":len(accessors)-2},
            "indices":len(accessors)-1,"material":add_material(name.split(':')[0])}]})
        node={"name":name,"mesh":len(meshes)-1}
        if extras: node["extras"]=extras
        nodes.append(node)
        return ver
    for name, items in comp.items():
        if name == 'facilities':
            continue
        ver = add_mesh(name, items, cleanup=name if name in ('markings','sidewalks') else None)
        if ver: verify[name]=ver
    # 設施：每件獨立 node/mesh，extras 保留 ID 與實例參數（件數依輸入）
    fac_by_id = collections.defaultdict(list); fac_props = {}
    for poly, base, thick, props in comp.get('facilities', []):
        fac_by_id[props['id']].append((poly, base, thick, props))
        fac_props[props['id']] = props
    fac_verify = {}
    for fid in sorted(fac_by_id):
        pr = fac_props[fid]
        extras = {"id":fid,"type":pr['type'],"scenario":pr['scenario'],
            "height_m":pr['height_m'],"layer":pr['layer'],
            "base_elevation_m":pr['base_elevation_m'],
            "elevation_source":pr['elevation_source'],
            "position_m":pr['position_m'],"dimensions":pr['dimensions'],
            "params":pr['params']}
        ver = add_mesh(f"facilities:{fid}", fac_by_id[fid], union=False, extras=extras)
        if ver: fac_verify[fid]=ver
    verify['facilities'] = {
        "independent_nodes": len(fac_verify),
        "triangles": sum(v['triangles'] for v in fac_verify.values()),
        "nonmanifold_edges": sum(v['nonmanifold_edges'] for v in fac_verify.values()),
        "winding_inconsistent_directed_edges": sum(v['winding_inconsistent_directed_edges'] for v in fac_verify.values()),
        "signed_volume_m3": round(sum(v['signed_volume_m3'] for v in fac_verify.values()),2)}
    gltf={"asset":{"version":"2.0","generator":"OpenRoad Taiwan export_components_r4.py"},
        "scene":0,"scenes":[{"nodes":list(range(len(nodes)))}],
        "nodes":nodes,"meshes":meshes,"materials":materials,
        "accessors":accessors,"bufferViews":views,
        "buffers":[{"byteLength":len(bin_data)}],
        "extras":{"unit":"m","up":"Y","origin_wgs84":[LON0,LAT0],
            "construction_range_m":R_BUILD,
            "elevation_note":"layer高程估算 -1=-5.5,0=0,1=5.5,2=11.0m，低可信度非實測；標線/停車/設施跟隨道路表面高程",
            "scenario_note":"現況(real)與改善(improvement)分開標示於各組件 scenario 欄位",
            "lrt_note":"輕軌僅登錄介面，本匯出未生成輕軌幾何，路權不得生成為一般道路或停車格",
            "note":"parking_estimated 為推算停車位置（非真實停車格），僅施工範圍內"}}
    js=json.dumps(gltf).encode()
    while len(js)%4: js+=b' '
    total=12+8+len(js)+8+len(bin_data)
    with open(path,'wb') as f:
        f.write(struct.pack('<III',0x46546C67,2,total))
        f.write(struct.pack('<II',len(js),0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II',len(bin_data),0x004E4942)); f.write(bin_data)
    return [n['name'] for n in nodes], verify

def main(argv=None):
    global S, LAT0, LON0, R_BUILD
    ap = argparse.ArgumentParser(description="3D 施工組件 GLB/GeoJSON 匯出")
    ap.add_argument("--scene", default=str(ROOT / "examples/scene.json"))
    ap.add_argument("--markings", default=str(ROOT / "examples/road_markings.json"))
    ap.add_argument("--facilities", default=str(ROOT / "examples/traffic_facilities.json"))
    ap.add_argument("--out-dir", default=str(ROOT / "examples/components"))
    ap.add_argument("--radius", type=float, default=300.0, help="施工裁切半徑 m")
    a = ap.parse_args(argv)
    R_BUILD = a.radius
    S = json.load(open(a.scene, encoding='utf-8')); LAT0, LON0 = S['meta']['center']
    markings = json.load(open(a.markings, encoding='utf-8')) if pathlib.Path(a.markings).exists() else {"markings": []}
    facilities = json.load(open(a.facilities, encoding='utf-8')) if pathlib.Path(a.facilities).exists() else {"facilities": []}
    out = pathlib.Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    comp, stats = collect(S, markings, facilities, out_dir=out, radius=a.radius)
    summary = {}
    for name, items in comp.items():
        json.dump({"type": "FeatureCollection",
                   "features": [feat(p, pr) for p, b, t, pr in items]},
                  open(out / f'{name}.geojson', 'w', encoding='utf-8'), ensure_ascii=False)
        json.dump([local(p, pr) for p, b, t, pr in items],
                  open(out / f'{name}.json', 'w', encoding='utf-8'), ensure_ascii=False)
        summary[name] = len(items)
    bn = boundary_nodes(S, a.radius)
    json.dump(bn, open(out / 'boundary_nodes.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    glb_path = out / 'scene_components.glb'
    nodes, verify = build_glb(comp, str(glb_path))
    data = open(glb_path, 'rb').read()
    magic, ver, length = struct.unpack('<III', data[:12])
    assert magic == 0x46546C67 and ver == 2 and length == len(data)
    manifest = {"summary": summary, "glb_nodes": nodes, "glb_bytes": len(data),
                "glb_file": glb_path.name,
                "construction_range_m": a.radius, "unit": "m", "up": "Y",
                "elevation_estimate_m": {str(k): v for k, v in ELEV.items()},
                "boundary_nodes_true_intersections": len(bn),
                "boundary_dist_error_max_m": round(max([abs(math.hypot(*n['pos_m'])-a.radius) for n in bn], default=0.0), 6),
                "boundary_error_note": "pos_m 四捨五入至 mm 後距原點與施工半徑之實際最大誤差",
                "stats": stats, "glb_verify": verify}
    json.dump(manifest, open(out / 'manifest.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(manifest, ensure_ascii=False, indent=1))
    return manifest

if __name__ == '__main__':
    main()
