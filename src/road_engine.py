#!/usr/bin/env python3
"""2D 道路生成器（參數化，Overpass/OSM 格式 JSON 輸入）。

用法:
  python src/road_engine.py --input examples/demo-overpass.json \
      --center 23.5000,121.0000 --out examples/scene.json
單位: 公尺。資料可信度五級:
  1 政府實測 / 2 OSM 明確標記 / 3 車道數推算 / 4 道路分類預設 / 5 人工確認修正(overrides 鎖定)
"""
import argparse, json, math, collections, os
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

CONF = {1:"政府實測",2:"OSM明確標記",3:"車道數推算",4:"道路分類預設",5:"人工確認修正"}
# 分類預設總寬(m)與預設車道數: (總寬, 車道, 人行道單側, 分隔島)
# 歷史預設參數（待專案審查確認）：分類預設低可信度，非實測。
# primary 11.0m 為單向每向；舊研究 18m 為雙向總寬，兩者皆保留為歷史預設，
# 不採單一固定寬度為主要道路共同標準；總寬/單向/車道/分隔島/路肩/停車帶/人行道獨立定義，
# 優先以電子地圖/正射/建築輪廓逐段校正，雙向分離以群組算完整橫斷面（分隔島只計一次）。
DEFAULTS = {
 "motorway":(15.0,4,0,0), "motorway_link":(6.0,1,0,0),
 "primary":(11.0,3,2.0,1.5), "primary_link":(7.0,2,1.5,0),
 "secondary":(14.0,4,2.0,1.0), "tertiary":(12.0,3,1.8,0),
 "tertiary_link":(7.0,2,1.5,0), "residential":(8.0,2,1.5,0),
 "service":(5.0,1,0,0), "pedestrian":(6.0,0,0,0),
 "footway":(2.0,0,0,0), "path":(2.0,0,0,0), "cycleway":(2.5,0,0,0),
 "unclassified":(8.0,2,1.5,0),
}

def project(lat, lon, lat0, lon0):
    x = (lon-lon0)*111320*math.cos(math.radians(lat0))
    y = (lat-lat0)*110540
    return [round(x,2), round(y,2)]

def ribbon(pts, left, right):
    """中心線 -> 路面多邊形。left/right 為沿行進方向左/右寬(m)，可為逐點 list（漸變/profile）。"""
    L = left if isinstance(left,list) else [left]*len(pts)
    R = right if isinstance(right,list) else [right]*len(pts)
    lp, rp = [], []
    for i,p in enumerate(pts):
        if i==0: dx,dy = pts[1][0]-p[0], pts[1][1]-p[1]
        elif i==len(pts)-1: dx,dy = p[0]-pts[i-1][0], p[1]-pts[i-1][1]
        else: dx,dy = pts[i+1][0]-pts[i-1][0], pts[i+1][1]-pts[i-1][1]
        n = math.hypot(dx,dy) or 1; nx,ny = -dy/n, dx/n  # 左法線
        lp.append([p[0]+nx*L[i], p[1]+ny*L[i]])
        rp.append([p[0]-nx*R[i], p[1]-ny*R[i]])
    return lp + rp[::-1]

def poly_area(poly):
    return abs(sum(poly[i][0]*poly[(i+1)%len(poly)][1]-poly[(i+1)%len(poly)][0]*poly[i][1]
                   for i in range(len(poly))))/2

def point_in_poly(pt, poly):
    x,y = pt; inside=False; n=len(poly)
    for i in range(n):
        x1,y1 = poly[i]; x2,y2 = poly[(i+1)%n]
        if (y1>y)!=(y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: inside=not inside
    return inside

def overlap_area_raster(a, b, step=0.5):
    xs=[p[0] for p in a+b]; ys=[p[1] for p in a+b]
    x0,x1,y0,y1=min(xs),max(xs),min(ys),max(ys)
    if x1<x0 or y1<y0: return 0.0
    # 只掃交集 bbox
    ax=[p[0] for p in a]; ay=[p[1] for p in a]; bx=[p[0] for p in b]; by=[p[1] for p in b]
    ix0,ix1=max(min(ax),min(bx)),min(max(ax),max(bx))
    iy0,iy1=max(min(ay),min(by)),min(max(ay),max(by))
    if ix1<=ix0 or iy1<=iy0: return 0.0
    cnt=0; x=ix0+step/2
    while x<ix1:
        y=iy0+step/2
        while y<iy1:
            if point_in_poly((x,y),a) and point_in_poly((x,y),b): cnt+=1
            y+=step
        x+=step
    return round(cnt*step*step,1)

def polyline_length(pts):
    return sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(pts,pts[1:]))

def resample(pts, step=10.0):
    """沿中心線每 step 公尺取樣，回傳 [(點, 弧長)]。"""
    out=[(pts[0],0.0)]; acc=0.0; next_at=step
    for a,b in zip(pts,pts[1:]):
        L=math.hypot(b[0]-a[0],b[1]-a[1])
        while L>0 and acc+L>=next_at:
            t=(next_at-acc)/L
            out.append(([a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t], next_at))
            next_at+=step
        acc+=L
    out.append((pts[-1],acc))
    return out

def project_to_polyline(p, pts):
    """點投影到折線：回傳 (距離, 投影點, 投影弧長, 總長, 所在段方向)。"""
    best=None; arc=0.0; total=polyline_length(pts)
    for a,b in zip(pts,pts[1:]):
        vx,vy=b[0]-a[0],b[1]-a[1]; L=math.hypot(vx,vy)
        t=0.0 if L==0 else max(0.0,min(1.0,((p[0]-a[0])*vx+(p[1]-a[1])*vy)/(L*L)))
        q=[a[0]+t*vx, a[1]+t*vy]; d=math.hypot(p[0]-q[0],p[1]-q[1])
        if best is None or d<best[0]:
            best=(d,q,arc+t*L,total,(vx/L,vy/L) if L else (1.0,0.0))
        arc+=L
    return best

def profile_at(road, arc):
    """依弧長內插逐節點 profile，回傳 (left_m, right_m)。"""
    pts=road["centerline"]; prof=road["profile"]; acc=0.0
    for i,(a,b) in enumerate(zip(pts,pts[1:])):
        L=math.hypot(b[0]-a[0],b[1]-a[1])
        if acc+L>=arc or i==len(pts)-2:
            t=0.0 if L==0 else max(0.0,min(1.0,(arc-acc)/L))
            return (prof[i]["left_m"]+(prof[i+1]["left_m"]-prof[i]["left_m"])*t,
                    prof[i]["right_m"]+(prof[i+1]["right_m"]-prof[i]["right_m"])*t)
        acc+=L
    return prof[-1]["left_m"], prof[-1]["right_m"]

def half_width_toward(road, arc, direction, toward_point, from_point):
    """該路段朝向對向車道那一側的半寬（左/右依幾何判定，不假設）。"""
    left,right=profile_at(road,arc)
    cross=direction[0]*(toward_point[1]-from_point[1])-direction[1]*(toward_point[0]-from_point[0])
    return left if cross>0 else right  # cross>0: 對向在行進方向左側

def median_of(vals):
    s=sorted(vals); n=len(s)
    return s[n//2] if n%2 else (s[n//2-1]+s[n//2])/2

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--input",default="raw-overpass.json")
    ap.add_argument("--center",default="23.5000,121.0000")
    ap.add_argument("--radius",type=float,default=400,help="擷取範圍半徑m（資料擷取，不等於施工範圍）")
    ap.add_argument("--build-radius",type=float,default=300,help="施工範圍半徑m（R2：與擷取範圍區分；邊界道路標記裁切與跨區銜接節點）")
    ap.add_argument("--overrides",default="overrides.json")
    ap.add_argument("--out",default="scene.json")
    ap.add_argument("--conflicts-out",default=None,help="預設與 --out 同目錄 conflicts.json")
    ap.add_argument("--source-label",default="OSM-format JSON input（來源由使用者確認）")
    ap.add_argument("--license-label",default="依輸入資料授權；OSM 資料為 ODbL © OpenStreetMap contributors")
    a=ap.parse_args()
    lat0,lon0=[float(v) for v in a.center.split(",")]
    d=json.load(open(a.input, encoding='utf-8'))
    nodes={e["id"]:(e["lat"],e["lon"]) for e in d["elements"] if e["type"]=="node"}
    ways=[e for e in d["elements"] if e["type"]=="way"]
    ov={}; band_ov=[]
    if os.path.exists(a.overrides):
        for o in json.load(open(a.overrides, encoding='utf-8')).get("overrides",[]):
            if not o.get("locked"): continue
            if o["target"].get("type")=="median_band": band_ov.append(o)
            elif "osm_id" in o["target"]: ov[o["target"]["osm_id"]]=o

    roads=[]; buildings=[]
    for w in ways:
        t=w.get("tags",{}); pts=[project(*nodes[n],lat0,lon0) for n in w.get("nodes",[]) if n in nodes]
        if len(pts)<2: continue
        if "building" in t:
            buildings.append({"osm_id":w["id"],"polygon":pts,"tags":{k:t[k] for k in t if k in("building","name","building:levels")}})
            continue
        if "highway" not in t: continue
        cls=t["highway"]; dw,dl,sidewalk,median=DEFAULTS.get(cls,(8.0,2,1.5,0))
        # 寬度與可信度
        if "width" in t:
            total=float(str(t["width"]).replace("m","")); level=2; src="OSM width 標籤"
        elif "lanes" in t:
            lanes=int(t["lanes"]); total=lanes*3.5+1.0; level=3; src=f"lanes={lanes}×3.5m+路肩1m"
        else:
            lanes=dl; total=dw; level=4; src=f"分類 {cls} 預設"
        if "lanes" in t: lanes=int(t["lanes"])
        else: lanes=dl
        left=right=total/2
        # 分段 profile: 逐點寬度（預設等寬；overrides/編輯可改成漸變）
        profile=[{"at_node":i,"left_m":round(left,2),"right_m":round(right,2)} for i in range(len(pts))]
        # 漸變由 overrides profile 參數指定，不寫死特定道路
        taper=None
        locked=False
        if w["id"] in ov:
            vals=ov[w["id"]]["values"]
            for p in profile:
                if "profile.left_width_m" in vals: p["left_m"]=vals["profile.left_width_m"]
                if "profile.right_width_m" in vals: p["right_m"]=vals["profile.right_width_m"]
            locked=True
            if ov[w["id"]].get("demo"):
                # 示範鎖定不是人工確認：維持低可信度，避免誤標第 5 級
                level=4; src="示範鎖定（待人工確認，非人工確認修正）"
            else:
                level=5; src="overrides 鎖定"
        layer=int(t.get("layer",0) or 0)
        roads.append({
          "osm_id":w["id"],"name":t.get("name",""),"class":cls,"oneway":t.get("oneway")=="yes",
          "layer":layer,"bridge":t.get("bridge")=="yes","tunnel":t.get("tunnel")=="yes",
          "centerline":pts,"node_ids":w.get("nodes",[]),
          "profile":profile,"lanes":lanes,"lane_width_m":3.5,
          "components":{"sidewalk_m":sidewalk,"median_m":median,
                        "parking_left":cls in("residential","tertiary"),"parking_right":cls in("residential","tertiary"),
                        "lane_markings":lanes>0},
          "confidence_level":level,"confidence":CONF[level],"width_source":src,
          "locked":locked,"taper":taper,
          "tags":{k:t[k] for k in t if k in("lanes","width","oneway","maxspeed","surface","ref","layer","bridge")},
        })

    # 雙向分離配對（同一條馬路只生成一條分隔島）:
    # 分隔島是兩條單向車道「之間」的空間，不是每條車道各自的組件。
    # 配對條件: 同名 + 皆 oneway + 同 layer + 行進方向相反且大致平行
    #           + 中心線間距 4~30m 的重疊長度足夠（排除同向連續路段與交流道匝道誤配）。
    def overall_dir(r):
        p,q=r["centerline"][0],r["centerline"][-1]
        n=math.hypot(q[0]-p[0],q[1]-p[1]) or 1
        return ((q[0]-p[0])/n,(q[1]-p[1])/n)
    pairs=[]; median_bands=[]
    named=[r for r in roads if r["name"] and r["oneway"]]
    for i,r in enumerate(named):
        for s in named[i+1:]:
            if r["name"]!=s["name"] or r["layer"]!=s["layer"]: continue
            d1,d2=overall_dir(r),overall_dir(s)
            if d1[0]*d2[0]+d1[1]*d2[1]>-0.7: continue  # 須反向大致平行
            # 重疊取樣: 兩邊各沿中心線每 10m 投影到對方，間距 4~30m 且投影不在對方端點外
            overlap=0
            for src,dst in ((r,s),(s,r)):
                for p,_arc in resample(src["centerline"]):
                    dist,_q,parc,total,_dir=project_to_polyline(p,dst["centerline"])
                    if 4<=dist<=30 and 5<parc<total-5: overlap+=1
            if overlap<3: continue
            # 分隔帶: 以較長路段為基準取樣，中線=兩中心線中點，
            # 寬度=兩線間距-兩側朝向分隔帶的半寬（可為負=推算寬度重疊，夾為 0 並標示）
            base,other=(r,s) if polyline_length(r["centerline"])>=polyline_length(s["centerline"]) else (s,r)
            bdir=overall_dir(base)
            # 先嚴格取樣估間距，再放寬端點投影（間距不超過中位數+3m）延伸到路段交界，
            # 避免分隔帶在配對路段接縫處斷開；放寬上限防止帶尾斜切進車道。
            strict_seps=[]
            for p,_arc in resample(base["centerline"],5.0):
                dist,_q,parc,total,_qd=project_to_polyline(p,other["centerline"])
                if 4<=dist<=30 and 5<parc<total-5: strict_seps.append(dist)
            if len(strict_seps)<2: continue
            dist_cap=min(30.0,median_of(strict_seps)+3.0)
            mids=[]; widths=[]; seps=[]
            for p,arc in resample(base["centerline"],5.0):
                dist,q,parc,total,qdir=project_to_polyline(p,other["centerline"])
                if not (4<=dist<=dist_cap): continue
                mid=[round((p[0]+q[0])/2,2),round((p[1]+q[1])/2,2)]
                if mids and math.hypot(mid[0]-mids[-1][0],mid[1]-mids[-1][1])<2: continue
                half_base=half_width_toward(base,arc,bdir,q,p)
                half_other=half_width_toward(other,parc,qdir,p,q)
                mids.append(mid); seps.append(dist); widths.append(dist-half_base-half_other)
            if len(mids)<2: continue
            band_id=f"median-{len(median_bands)+1}"
            width_med=round(median_of(widths),2)
            band={"id":band_id,"name":r["name"],"ways":[r["osm_id"],s["osm_id"]],
                  "layer":r["layer"],"centerline":mids,
                  "width_m":max(0.0,width_med),
                  "width_profile_m":[round(max(0.0,w),2) for w in widths],
                  "raw_width_median_m":width_med,
                  "width_clamped":width_med<0,
                  "separation_median_m":round(median_of(seps),2),
                  "length_m":round(polyline_length(mids),1),
                  "confidence_level":4,"confidence":CONF[4],
                  "source":"兩中心線間距-兩側半寬（推算；待實測寬度複核）",
                  "locked":False}
            # 人工修正鎖定: overrides 中 type=median_band 且名稱/路段吻合者優先，重新生成不覆蓋
            for o in band_ov:
                tgt=o["target"]; vals=o.get("values",{})
                if tgt.get("name")==r["name"] and "median_band_width_m" in vals and \
                   (not tgt.get("ways") or set(tgt["ways"])&set(band["ways"])):
                    band["width_m"]=float(vals["median_band_width_m"])
                    band["width_profile_m"]=[band["width_m"]]*len(mids)
                    band["confidence_level"]=5; band["confidence"]=CONF[5]
                    band["source"]="overrides 鎖定（人工修正）"; band["locked"]=True
            band["polygon"]=ribbon(mids,[w/2 for w in band["width_profile_m"]],
                                        [w/2 for w in band["width_profile_m"]])
            median_bands.append(band)
            pairs.append({"name":r["name"],"ways":[r["osm_id"],s["osm_id"]],
                          "separation_median_m":band["separation_median_m"],
                          "median_band_id":band_id,"median_width_m":band["width_m"],
                          "relation":"dual_carriageway(同名反向平行配對推算)"})
    # 分隔島歸屬修正: 單向路段不設中心分隔島（已配對者的分隔島即上方分隔帶組件）；
    # 未分離的雙向道路維持中心分隔島。
    paired_ids=set()
    for p in pairs: paired_ids.update(p["ways"])
    for r in roads:
        if r["oneway"]:
            if r["components"]["median_m"]>0:
                r["components"]["median_default_removed_m"]=r["components"]["median_m"]
            r["components"]["median_m"]=0
            r["components"]["median_note"]=("雙向分離: 分隔島為兩車道間分隔帶組件"
                if r["osm_id"] in paired_ids else "單向路段不設中心分隔島")
        r["dual_carriageway"]={"paired":r["osm_id"] in paired_ids,
            "paired_with":sorted({w for p in pairs if r["osm_id"] in p["ways"] for w in p["ways"] if w!=r["osm_id"]}),
            "median_band_ids":[b["id"] for b in median_bands if r["osm_id"] in b["ways"]]}

    # 路口: 被 >=2 條道路共用的節點（同 layer 才算平面路口）
    node_roads=collections.defaultdict(list)
    for r in roads:
        for nid in r["node_ids"]: node_roads[nid].append(r)
    intersections=[]
    for nid,rs in node_roads.items():
        if len(rs)<2 or nid not in nodes: continue
        layers=sorted(set(r["layer"] for r in rs))
        names=sorted(set(r["name"] for r in rs if r["name"]))
        deg=len(rs)
        kind="十字" if deg>=4 else "T字" if deg==3 else "連接"
        intersections.append({"node_id":nid,"pos":project(*nodes[nid],lat0,lon0),
          "roads":[r["osm_id"] for r in rs],"names":names,"degree":deg,
          "layers":layers,"grade_separated":len(layers)>1,"kind":kind if len(layers)==1 else "立體交叉(分層,不連接)"})

    # 連通性（分層）: 每 layer 圖連通分量
    conn={}
    for layer in sorted(set(r["layer"] for r in roads)):
        adj=collections.defaultdict(set)
        for r in roads:
            if r["layer"]!=layer: continue
            for x,y in zip(r["node_ids"],r["node_ids"][1:]):
                adj[x].add(y); adj[y].add(x)
        seen=set(); comps=[]
        for n in adj:
            if n in seen: continue
            stack=[n]; comp=[]
            while stack:
                c=stack.pop()
                if c in seen: continue
                seen.add(c); comp.append(c); stack+=list(adj[c]-seen)
            comps.append(len(comp))
        conn[str(layer)]={"nodes":len(adj),"components":len(comps),"largest":max(comps) if comps else 0}

    # 衝突檢查: 路面多邊形 vs 建築（保留原輪廓，不刪不縮不移）
    conflicts=[]
    for r in roads:
        if r["class"] in("footway","path","cycleway"): continue
        poly=ribbon(r["centerline"],[p["left_m"] for p in r["profile"]],[p["right_m"] for p in r["profile"]])
        for b in buildings:
            area=overlap_area_raster(poly,b["polygon"])
            if area>=1.0:
                conflicts.append({"building_osm_id":b["osm_id"],"road_osm_id":r["osm_id"],
                  "road_name":r["name"] or r["class"],"component":"路面",
                  "overlap_m2":area,"road_confidence":r["confidence"],
                  "note":"保留原始建築輪廓，未刪除/縮小/移動；多為寬度推算造成，待實測寬度複核"})
    # 分隔帶組件同樣做建築衝突檢查（保留原輪廓，不刪不縮不移）
    for band in median_bands:
        if band["width_m"]<=0: continue
        for b in buildings:
            area=overlap_area_raster(band["polygon"],b["polygon"])
            if area>=1.0:
                conflicts.append({"building_osm_id":b["osm_id"],"road_osm_id":band["ways"][0],
                  "road_name":band["name"],"component":"分隔帶",
                  "overlap_m2":area,"road_confidence":band["confidence"],
                  "note":"保留原始建築輪廓，未刪除/縮小/移動；分隔帶寬度為推算，待實測複核"})
    conflicts.sort(key=lambda c:-c["overlap_m2"])

    # ===== 路口幾何融合（路面 union、轉角圓角、分隔帶路口開口）=====
    # 用 shapely 做真正的 union/fillet/裁切，批次套用全區，不是逐路口手繪。
    # 路面: 同 layer 道路 ribbon union 成連續面 -> 路口凹角（支路接入主路的內角）
    #       以圓角 fillet 連接兩路邊線（喇叭口順接），不再多邊形疊貼留縫/尖角。
    # 分隔帶: 在穿越道路處中斷，開口寬=穿越道路寬，兩端圓頭收頭並退縮，不擋車。
    # 人行道: 擴寬 ribbon union 後減路面，路口轉角連續；車道線/停車格在路口裁切中斷。
    try:
        from shapely.geometry import Polygon as ShPoly, LineString as ShLine, Point as ShPoint
        from shapely.ops import unary_union as sh_union
    except ImportError:
        raise SystemExit("需要 shapely 做路口幾何融合: pip install shapely")
    NON_PAVE = ("footway", "path", "cycleway")
    def road_poly(r, extra=0.0):
        return ShPoly(ribbon(r["centerline"],
                             [p["left_m"]+extra for p in r["profile"]],
                             [p["right_m"]+extra for p in r["profile"]])).buffer(0)
    def polys_of(geom):
        if geom.is_empty: return []
        return list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
    def coords_of(poly):
        return [[round(x, 2), round(y, 2)] for x, y in poly.exterior.coords]
    def rings_of(poly):
        # [外環, 洞1, 洞2...] 街廓是路面 union 的洞，不可丟棄否則整區填滿
        return [coords_of(poly)] + [[[round(x, 2), round(y, 2)] for x, y in h.coords]
                                    for h in poly.interiors]
    # 轉角半徑依路口最高道路等級（一般小客車最小轉彎半徑約 5.5~6m，貨車需更大）
    CLASS_R = {"motorway": 12, "motorway_link": 10, "primary": 9, "primary_link": 8,
               "secondary": 8, "tertiary": 7, "tertiary_link": 7, "residential": 6,
               "service": 5, "unclassified": 6, "pedestrian": 4}
    road_by_id = {r["osm_id"]: r for r in roads}
    junction_pts = []  # (x, y, R)
    for it in intersections:
        if it["grade_separated"]: continue
        R = max([CLASS_R.get(road_by_id[i]["class"], 6) for i in it["roads"]
                 if i in road_by_id and road_by_id[i]["class"] not in NON_PAVE] or [6])
        it["corner_radius_m"] = R
        junction_pts.append((it["pos"][0], it["pos"][1], R))
    def fillet_ring(coords, stats):
        pts = [tuple(p) for p in coords[:-1]] if coords[0] == coords[-1] else [tuple(p) for p in coords]
        if len(pts) < 4: return coords
        area2 = sum(pts[i][0]*pts[(i+1) % len(pts)][1] - pts[(i+1) % len(pts)][0]*pts[i][1]
                    for i in range(len(pts)))
        ccw = area2 > 0
        out = []
        n = len(pts)
        for i in range(n):
            prev, V, nxt = pts[i-1], pts[i], pts[(i+1) % n]
            u1 = (V[0]-prev[0], V[1]-prev[1]); u2 = (nxt[0]-V[0], nxt[1]-V[1])
            l1, l2 = math.hypot(*u1), math.hypot(*u2)
            if l1 < 0.5 or l2 < 0.5:
                out.append(V); continue
            u1 = (u1[0]/l1, u1[1]/l1); u2 = (u2[0]/l2, u2[1]/l2)
            cross = u1[0]*u2[1] - u1[1]*u2[0]; dot = u1[0]*u2[0] + u1[1]*u2[1]
            delta = math.atan2(cross, dot)
            reflex = (delta < -0.3) if ccw else (delta > 0.3)  # 路口內角（凹角）
            if not reflex:
                out.append(V); continue
            near = [(math.hypot(V[0]-jx, V[1]-jy), R) for jx, jy, R in junction_pts
                    if math.hypot(V[0]-jx, V[1]-jy) < 35]
            if not near:
                out.append(V); continue
            R = min(near)[1]
            t = R * math.tan(abs(delta)/2)
            t = min(t, 0.45*l1, 0.45*l2)
            if t < 1.0:
                out.append(V); continue
            r_eff = t / math.tan(abs(delta)/2)
            T1 = (V[0]-u1[0]*t, V[1]-u1[1]*t); T2 = (V[0]+u2[0]*t, V[1]+u2[1]*t)
            # 圓心在凹口外側，距兩邊線 r_eff
            s = 1 if ccw else -1
            C = (T1[0] + s*u1[1]*r_eff, T1[1] - s*u1[0]*r_eff)
            a1 = math.atan2(T1[1]-C[1], T1[0]-C[0]); a2 = math.atan2(T2[1]-C[1], T2[0]-C[0])
            av = math.atan2(V[1]-C[1], V[0]-C[0])
            # 選經過 av 方向的弧
            def norm(a):
                while a > math.pi: a -= 2*math.pi
                while a < -math.pi: a += 2*math.pi
                return a
            d_ccw = norm(a2-a1) % (2*math.pi); d_v = norm(av-a1) % (2*math.pi)
            sweep = d_ccw if d_v <= d_ccw else d_ccw - 2*math.pi
            steps = max(4, int(abs(sweep)/0.25))
            for k in range(steps+1):
                a = a1 + sweep*k/steps
                out.append((round(C[0]+r_eff*math.cos(a), 2), round(C[1]+r_eff*math.sin(a), 2)))
            stats.append({"pos": [round(V[0], 1), round(V[1], 1)],
                          "radius_m": round(r_eff, 1), "design_radius_m": R})
        return out
    pavement_surfaces, sidewalk_surfaces, footway_surfaces = [], [], []
    fillet_stats = []
    pavement_by_layer = {}
    for layer in sorted(set(r["layer"] for r in roads)):
        pave = [road_poly(r) for r in roads if r["layer"] == layer and r["class"] not in NON_PAVE]
        if not pave: continue
        union = sh_union(pave).buffer(0)
        # fillet 後重建（凹角圓角，支路邊線順接主路）
        new_polys = []
        for poly in polys_of(union):
            ext = fillet_ring(list(poly.exterior.coords), fillet_stats)
            holes = [fillet_ring(list(h.coords), fillet_stats) for h in poly.interiors]
            try:
                np_ = ShPoly(ext, holes).buffer(0)
            except Exception:
                np_ = poly
            new_polys.extend(polys_of(np_))
        fused = sh_union(new_polys).buffer(0) if new_polys else union
        pavement_by_layer[layer] = fused
        pavement_surfaces.append({"layer": layer,
            "polygons": [rings_of(p.simplify(0.05)) for p in polys_of(fused) if p.area > 1]})
        sw = [road_poly(r, r["components"]["sidewalk_m"]) for r in roads
              if r["layer"] == layer and r["components"]["sidewalk_m"] > 0
              and r["class"] not in NON_PAVE]
        if sw:
            sw_geom = sh_union(sw).difference(fused).buffer(0)
            sidewalk_surfaces.append({"layer": layer,
                "polygons": [rings_of(p.simplify(0.05)) for p in polys_of(sw_geom) if p.area > 0.5]})
        fw = [road_poly(r) for r in roads if r["layer"] == layer and r["class"] in NON_PAVE]
        if fw:
            fw_geom = sh_union(fw).buffer(0)
            footway_surfaces.append({"layer": layer,
                "polygons": [rings_of(p.simplify(0.05)) for p in polys_of(fw_geom) if p.area > 0.5]})
    # 分隔帶路口開口 + 圓頭收頭（全區所有分隔帶×穿越道路）
    median_openings = []
    for band in median_bands:
        band["segments"] = []
        if band["width_m"] <= 0:
            band["polygon"] = []
        bl = ShLine(band["centerline"])
        crossings = []
        for r in roads:
            if r["layer"] != band["layer"] or r["osm_id"] in band["ways"] \
               or r["class"] in NON_PAVE:
                continue
            rp = road_poly(r)
            if rp.intersects(bl) and rp.intersection(bl).length > 0.5:
                crossings.append((r, rp))
        setback = band["width_m"]/2 + 1.0  # 收頭退縮，避免侵入轉彎路徑
        for r, rp in crossings:
            inter = rp.intersection(bl)
            median_openings.append({"band_id": band["id"], "band_name": band["name"],
                "crossing_road": r["name"] or r["class"], "crossing_osm_id": r["osm_id"],
                "opening_width_m": round(inter.length, 1),
                "pos": [round(inter.centroid.x, 1), round(inter.centroid.y, 1)]})
        if band["width_m"] <= 0 or not band["polygon"]:
            continue
        geom = ShPoly(band["polygon"]).buffer(0)
        if crossings:
            cut = sh_union([rp.buffer(setback) for _r, rp in crossings])
            geom = geom.difference(cut).buffer(0)
            # 圓頭收頭: 中心線被切斷處端點加半圓（半徑=帶寬/2，鼻尖退縮 1m 不入開口）
            rest = bl.difference(cut)
            lines = list(rest.geoms) if rest.geom_type == "MultiLineString" else [rest]
            discs = []
            for ln in lines:
                if ln.length < 1: continue
                for end in (ln.coords[0], ln.coords[-1]):
                    if any(rp.distance(ShPoint(end)) < setback + 2 for _r, rp in crossings):
                        discs.append(ShPoint(end).buffer(band["width_m"]/2, quad_segs=12))
            if discs:
                geom = sh_union([geom] + discs).buffer(0)
        band["segments"] = [{"polygon": coords_of(p.simplify(0.03))}
                            for p in polys_of(geom) if p.area > 0.2]
        band["openings"] = [o for o in median_openings if o["band_id"] == band["id"]]
    # 未分離雙向道路中心分隔島線: 路口裁切（本區無案例，邏輯保留）
    median_lines = []
    for r in roads:
        if r["oneway"] or r["components"]["median_m"] <= 0: continue
        others = [road_poly(o) for o in roads if o is not r and o["layer"] == r["layer"]
                  and o["class"] not in NON_PAVE and set(o["node_ids"]) & set(r["node_ids"])]
        geom = ShLine(r["centerline"])
        if others: geom = geom.difference(sh_union(others))
        lines = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
        for ln in lines:
            if ln.length > 2:
                median_lines.append({"road_osm_id": r["osm_id"], "width_m": r["components"]["median_m"],
                    "points": [[round(x, 2), round(y, 2)] for x, y in ln.coords]})
    # 車道線: 路口內中斷（減穿越道路面 + 路口節點圓，留停止線距離）
    lane_markings = []
    node_pos = {}
    for r in roads:
        for nid, p in zip(r["node_ids"], r["centerline"]):
            node_pos[nid] = p
    for r in roads:
        if r["lanes"] <= 1 or r["class"] in NON_PAVE: continue
        tot = r["profile"][0]["left_m"] + r["profile"][0]["right_m"]
        cuts = []
        for o in roads:
            if o is r or o["layer"] != r["layer"] or o["class"] in NON_PAVE: continue
            if set(o["node_ids"]) & set(r["node_ids"]):
                cuts.append(road_poly(o))
        for nid in r["node_ids"]:
            sharers = [o for o in roads if o is not r and nid in o["node_ids"]
                       and o["layer"] == r["layer"] and o["class"] not in NON_PAVE]
            if sharers and nid in node_pos:
                rad = max((o["profile"][0]["left_m"]+o["profile"][0]["right_m"])/2
                          for o in sharers) + 1.5
                cuts.append(ShPoint(node_pos[nid]).buffer(rad))
        cut_geom = sh_union(cuts) if cuts else None
        for i in range(1, r["lanes"]):
            off = r["profile"][0]["left_m"] - tot*i/r["lanes"]
            pts = []
            cl = r["centerline"]
            for k, p in enumerate(cl):
                if k == 0: dx, dy = cl[1][0]-p[0], cl[1][1]-p[1]
                elif k == len(cl)-1: dx, dy = p[0]-cl[k-1][0], p[1]-cl[k-1][1]
                else: dx, dy = cl[k+1][0]-cl[k-1][0], cl[k+1][1]-cl[k-1][1]
                nn = math.hypot(dx, dy) or 1
                pts.append((p[0]-dy/nn*off, p[1]+dx/nn*off))
            geom = ShLine(pts)
            if cut_geom is not None: geom = geom.difference(cut_geom)
            lines = list(geom.geoms) if geom.geom_type == "MultiLineString" else [geom]
            for ln in lines:
                if ln.length > 3:
                    lane_markings.append({"road_osm_id": r["osm_id"],
                        "points": [[round(x, 2), round(y, 2)] for x, y in ln.coords]})
    # 推算停車位置（非真實停車格）: 排除路口範圍（其他道路面內 / 路口節點 8m 內）
    parking_points = []
    junction_node_pts = [ShPoint(it["pos"]) for it in intersections if not it["grade_separated"]]
    for r in roads:
        c = r["components"]
        if r["class"] in NON_PAVE: continue
        others = [road_poly(o) for o in roads if o is not r and o["layer"] == r["layer"]
                  and o["class"] not in NON_PAVE and set(o["node_ids"]) & set(r["node_ids"])]
        other_geom = sh_union(others) if others else None
        for side, on in ((1, c["parking_left"]), (-1, c["parking_right"])):
            if not on: continue
            off = (r["profile"][0]["left_m"]-1.0) if side > 0 else -(r["profile"][0]["right_m"]-1.0)
            cl = r["centerline"]; pts = []
            for k, p in enumerate(cl):
                if k == 0: dx, dy = cl[1][0]-p[0], cl[1][1]-p[1]
                elif k == len(cl)-1: dx, dy = p[0]-cl[k-1][0], p[1]-cl[k-1][1]
                else: dx, dy = cl[k+1][0]-cl[k-1][0], cl[k+1][1]-cl[k-1][1]
                nn = math.hypot(dx, dy) or 1
                pts.append((p[0]-dy/nn*off, p[1]+dx/nn*off))
            for a_, b_ in zip(pts, pts[1:]):
                seg_len = math.hypot(b_[0]-a_[0], b_[1]-a_[1])
                ang = math.degrees(math.atan2(b_[1]-a_[1], b_[0]-a_[0]))
                d = 3.0
                while d < seg_len - 3:
                    t = d/seg_len
                    p = (a_[0]+(b_[0]-a_[0])*t, a_[1]+(b_[1]-a_[1])*t)
                    sp = ShPoint(p)
                    if other_geom is not None and other_geom.contains(sp):
                        d += 6; continue
                    if any(sp.distance(jp) < 8 for jp in junction_node_pts):
                        d += 6; continue
                    parking_points.append({"road_osm_id": r["osm_id"],
                        "pos": [round(p[0], 2), round(p[1], 2)], "angle_deg": round(ang, 1),
                        "estimated": True, "kind": "推算停車位置（非真實停車格）",
                        "source": "引擎依路寬預設與6m間距推算，未經現場/政府格位資料驗證",
                        "confidence": "推算（低可信度）", "confidence_level": 4})
                    d += 6
    # ===== 通行順暢測試: 車道圖路徑（尊重單向）+ 行車路徑幾何檢查 =====
    import heapq
    graph = collections.defaultdict(list)
    for r in roads:
        if r["class"] in NON_PAVE or r["layer"] != 0: continue
        for (n1, p1), (n2, p2) in zip(zip(r["node_ids"], r["centerline"]),
                                      zip(r["node_ids"][1:], r["centerline"][1:])):
            w = math.hypot(p2[0]-p1[0], p2[1]-p1[1])
            graph[n1].append((n2, w, r)); 
            if not r["oneway"]: graph[n2].append((n1, w, r))
    def nearest_node(xy, road_name=None, direction=None):
        cand = node_pos
        if road_name:
            cand = {}
            for r in roads:
                if r["name"] != road_name: continue
                if direction and r["oneway"]:
                    a_, b_ = r["centerline"][0], r["centerline"][-1]
                    if (b_[0]-a_[0])*direction[0] + (b_[1]-a_[1])*direction[1] <= 0: continue
                for n in r["node_ids"]:
                    if n in node_pos: cand[n] = node_pos[n]
        return min(cand, key=lambda n: math.hypot(cand[n][0]-xy[0], cand[n][1]-xy[1]))
    def route(start_xy, end_xy, s_road=None, e_road=None):
        d = (end_xy[0]-start_xy[0], end_xy[1]-start_xy[1])
        s = nearest_node(start_xy, s_road, d)
        e = nearest_node(end_xy, e_road, d)
        dist = {s: 0.0}; prev = {}; pq = [(0.0, s)]
        while pq:
            d, n = heapq.heappop(pq)
            if n == e: break
            if d > dist.get(n, 1e18): continue
            for m, w, r in graph[n]:
                if d+w < dist.get(m, 1e18):
                    dist[m] = d+w; prev[m] = (n, r); heapq.heappush(pq, (d+w, m))
        if e not in dist and e != s: return None
        path = [e]; rds = []
        while path[-1] != s:
            n, r = prev[path[-1]]; rds.append(r); path.append(n)
        return path[::-1], rds[::-1]
    def drive_path(node_path, rds):
        # 靠右行駛車道偏移: 雙向路右偏 1.8m，單向分離路走中間車道（偏移 0）
        pts = [tuple(node_pos[n]) for n in node_path]
        offs = []
        for r in rds:
            offs.append(0.0 if r["oneway"] else 1.8)
        seg_pts = []
        for i, (a_, b_) in enumerate(zip(pts, pts[1:])):
            dx, dy = b_[0]-a_[0], b_[1]-a_[1]; nn = math.hypot(dx, dy) or 1
            # 右側法線 (dy,-dx)/n
            ox, oy = dy/nn*offs[i], -dx/nn*offs[i]
            seg_pts.append(((a_[0]+ox, a_[1]+oy), (b_[0]+ox, b_[1]+oy)))
        # 串接 + 轉角圓弧（半徑 7m，不足則縮小）
        out = [seg_pts[0][0]]; min_R = None
        for i in range(len(seg_pts)-1):
            a_, V = seg_pts[i]; _b, nxt = seg_pts[i+1]
            u1 = (V[0]-a_[0], V[1]-a_[1]); u2 = (nxt[0]-V[0], nxt[1]-V[1])
            l1, l2 = math.hypot(*u1), math.hypot(*u2)
            if l1 < 0.1 or l2 < 0.1: continue
            u1 = (u1[0]/l1, u1[1]/l1); u2 = (u2[0]/l2, u2[1]/l2)
            delta = math.atan2(u1[0]*u2[1]-u1[1]*u2[0], u1[0]*u2[0]+u1[1]*u2[1])
            if abs(delta) < 0.12:
                out.append(V); continue
            R = 7.0; t = R*math.tan(abs(delta)/2)
            t = min(t, 0.45*l1, 0.45*l2, 14.0)
            r_eff = t/math.tan(abs(delta)/2)
            if abs(delta) > 0.5:
                min_R = r_eff if min_R is None else min(min_R, r_eff)
            T1 = (V[0]-u1[0]*t, V[1]-u1[1]*t); T2 = (V[0]+u2[0]*t, V[1]+u2[1]*t)
            s = 1 if delta > 0 else -1  # 左轉圓心在左側
            C = (T1[0]-s*u1[1]*r_eff, T1[1]+s*u1[0]*r_eff)
            a1 = math.atan2(T1[1]-C[1], T1[0]-C[0]); a2 = math.atan2(T2[1]-C[1], T2[0]-C[0])
            def norm(a):
                while a > math.pi: a -= 2*math.pi
                while a < -math.pi: a += 2*math.pi
                return a
            sweep = norm(a2-a1)
            steps = max(4, int(abs(sweep)/0.2))
            out.append(T1)
            for k in range(1, steps):
                a = a1 + sweep*k/steps
                out.append((C[0]+r_eff*math.cos(a), C[1]+r_eff*math.sin(a)))
            out.append(T2)
        out.append(seg_pts[-1][1])
        # 去除過近點
        clean = [out[0]]
        for p in out[1:]:
            if math.hypot(p[0]-clean[-1][0], p[1]-clean[-1][1]) > 0.3: clean.append(p)
        return clean, min_R
    median_geom = sh_union([ShPoly(seg["polygon"]) for b in median_bands
                            for seg in b["segments"]]) if any(b["segments"] for b in median_bands) else None
    pave0 = pavement_by_layer.get(0)
    # 通行示範路徑：由 scene 路口通用推導（主路直行/橫交路直行），不寫死路名座標
    ROUTES = []
    _by_id = {r["osm_id"]: r for r in roads}
    for _inter in intersections:
        _ids = [i for i in _inter.get("roads", []) if i in _by_id]
        if len(_ids) < 2 or _inter.get("grade_separated"):
            continue
        for _rid in _ids[:2]:
            _r = _by_id[_rid]; _cl = _r["centerline"]
            _s, _e = _cl[0], _cl[-1]
            # 起訖點向中心內縮，避免端點在施工範圍外
            def _shrink(p, c=_inter["pos"], f=0.55):
                return (c[0] + (p[0]-c[0])*f, c[1] + (p[1]-c[1])*f)
            ROUTES.append((f"{_r.get('name') or _rid} 直行穿越路口",
                           _shrink(_s), _shrink(_e), "#ffd400",
                           _r.get("name"), _r.get("name")))
        break
    demo_paths, traffic_tests = [], []
    for name, s_xy, e_xy, color, s_road, e_road in ROUTES:
        rt = route(s_xy, e_xy, s_road, e_road)
        if not rt:
            traffic_tests.append({"route": name, "connected": False}); continue
        node_path, rds = rt
        pts, min_R = drive_path(node_path, rds)
        line = ShLine(pts)
        samples = [line.interpolate(d) for d in
                   [i*2.0 for i in range(int(line.length//2)+1)]]
        on_pave = sum(1 for p in samples if pave0 is not None and pave0.buffer(0.5).contains(p))
        med_dist = round(line.distance(median_geom), 2) if median_geom is not None else None
        ok = on_pave == len(samples) and (med_dist is None or med_dist >= 0.9)
        traffic_tests.append({"route": name, "connected": True,
            "roads": sorted(set(r["name"] or r["class"] for r in rds)),
            "length_m": round(line.length), "min_turn_radius_m": round(min_R, 1) if min_R else None,
            "on_pavement": f"{on_pave}/{len(samples)}",
            "median_clearance_m": med_dist, "pass": ok})
        demo_paths.append({"name": name, "color": color,
            "points": [[round(x, 2), round(y, 2)] for x, y in pts]})
    junction_report = {
        "fillet_corners": len(fillet_stats),
        "fillet_radius_median_m": round(median_of([f["radius_m"] for f in fillet_stats]), 1) if fillet_stats else None,
        "fillet_radius_min_m": min([f["radius_m"] for f in fillet_stats], default=None),
        "median_openings": median_openings,
        "lane_marking_segments": len(lane_markings),
        "parking_points": len(parking_points),
        "traffic_tests": traffic_tests,
        "note": "轉角半徑依道路等級: primary 9m/tertiary 7m/residential 6m（小客車最小轉彎半徑約5.5~6m，貨車需更大或可跨越式分隔島）",
    }
    print(f"junction fusion: fillets={len(fillet_stats)} openings={len(median_openings)} "
          f"markings={len(lane_markings)} parking={len(parking_points)}")
    for o in median_openings:
        print(f"  opening {o['band_id']} {o['band_name']} x {o['crossing_road']} width={o['opening_width_m']}m at {o['pos']}")
    for t in traffic_tests:
        print("  traffic", t)

    # R2-1 擷取範圍 vs 施工範圍 + 跨區銜接
    for r in roads:
        ds=[math.hypot(x,y) for x,y in r["centerline"]]
        r["in_capture_range"]=all(d<=a.radius+1e-6 for d in ds)
        r["in_construction_range"]=any(d<=a.build_radius for d in ds)
        r["clipped_at_construction_boundary"]=r["in_construction_range"] and not all(d<=a.build_radius for d in ds)
    boundary_nodes=[]
    for r in roads:
        if not r["clipped_at_construction_boundary"]: continue
        for nid,(x,y) in zip(r["node_ids"],r["centerline"]):
            if math.hypot(x,y)>a.build_radius:
                boundary_nodes.append({"boundary_node_id":f"BN-{r['osm_id']}-{nid}","osm_node_id":nid,
                  "road_osm_id":r["osm_id"],"road_name":r["name"],"pos_m":[round(x,2),round(y,2)],
                  "layer":r["layer"],"oneway":r["oneway"],
                  "neighbor_interface":"鄰區以 osm_node_id+road_osm_id 對接，座標原點/投影須一致（見 manifest）"})
    scene={"meta":{"center":[lat0,lon0],"radius_m":a.radius,"unit":"m",
             "source":a.source_label,
             "license":a.license_label,
             "capture_range":{"radius_m":a.radius,"note":"資料擷取範圍（Overpass查詢），非施工範圍"},
             "construction_range":{"radius_m":a.build_radius,"note":"施工範圍：僅此範圍內幾何交付施工；邊界道路標 clipped_at_construction_boundary，跨區以 boundary_nodes 銜接"},
             "parking_note":"parking_points 為推算停車位置（非真實停車格），estimated=true"},
           "roads":roads,"buildings":buildings,"intersections":intersections,
           "dual_carriageway_pairs":pairs,"median_bands":median_bands,
           "pavement_surfaces":pavement_surfaces,"sidewalk_surfaces":sidewalk_surfaces,
           "footway_surfaces":footway_surfaces,"median_lines":median_lines,
           "lane_markings":lane_markings,"parking_points":parking_points,
           "demo_paths":demo_paths,"junction_report":junction_report,
           "connectivity_by_layer":conn,"conflicts":conflicts,"boundary_nodes":boundary_nodes}
    os.makedirs(os.path.dirname(os.path.abspath(a.out)),exist_ok=True)
    json.dump(scene,open(a.out, "w", encoding='utf-8'),ensure_ascii=False)
    _conf=a.conflicts_out or os.path.join(os.path.dirname(os.path.abspath(a.out)),"conflicts.json")
    json.dump(conflicts,open(_conf, "w", encoding='utf-8'),ensure_ascii=False,indent=1)
    print(f"roads={len(roads)} buildings={len(buildings)} intersections={len(intersections)} "
          f"grade_separated={sum(1 for i in intersections if i['grade_separated'])} "
          f"conflicts={len(conflicts)} pairs={len(pairs)} median_bands={len(median_bands)} conn={conn}")
    for band in median_bands:
        print(f"  band {band['id']} {band['name']} ways={band['ways']} sep_med={band['separation_median_m']}m "
              f"width={band['width_m']}m raw_med={band['raw_width_median_m']}m len={band['length_m']}m")
    print("oneway median_m>0:",sum(1 for r in roads if r["oneway"] and r["components"]["median_m"]>0),
          "two-way median_m>0:",sum(1 for r in roads if not r["oneway"] and r["components"]["median_m"]>0))
    print("confidence:",collections.Counter(r["confidence"] for r in roads))

if __name__=="__main__": main()
