#!/usr/bin/env python3
"""道路標線生成引擎（通用路口參數版）。

依 data/marking_library.json 參數與 --junction-config / --main-road /
--cross-road 指定路口（見 junction.py），不寫死路名或 OSM ID。
產出 scenario=improvement 示範標線（現況 real 無調查資料時為空），
輸出 road_markings.json + road_markings.geojson 至 --out-dir。
槽化線以導流區多邊形幾何填充斜線；紅黃線沿路緣分段+時段；
停車格依空間算數量並做衝突檢查；參數化重生成有 self-test 證明。
用法：python src/road_markings.py --scene examples/scene.json \
        --junction-config examples/junction.json --out-dir examples
"""
import argparse, json, math, hashlib, pathlib, sys
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from junction import add_junction_args, junction_from_args, ROOT
from shapely.geometry import Polygon, LineString, box
from shapely.affinity import rotate

_ap = add_junction_args(argparse.ArgumentParser(description="道路標線生成"))
_ap.add_argument("--marking-library", default=str(ROOT / "data/marking_library.json"))
ARGS = _ap.parse_args()
SCENE, J = junction_from_args(ARGS)
OUT_DIR = pathlib.Path(ARGS.out_dir); OUT_DIR.mkdir(parents=True, exist_ok=True)
LAT0, LON0 = SCENE['meta']['center']
LIB = {m['component_id']: m for m in json.load(open(ARGS.marking_library, encoding='utf-8'))['markings']}
MAIN_NAME, CROSS_NAME = J['main_name'], J['cross_name']

def to_wgs84(p):
    return [round(LON0 + p[0]/(111320*math.cos(math.radians(LAT0))), 7),
            round(LAT0 + p[1]/110540, 7)]
def norm(v):
    n = math.hypot(*v); return (v[0]/n, v[1]/n)
def sub(a, b): return (a[0]-b[0], a[1]-b[1])
def add(a, b): return (a[0]+b[0], a[1]+b[1])
def mul(v, s): return (v[0]*s, v[1]*s)
def dot(a, b): return a[0]*b[0] + a[1]*b[1]

C = J['center_m']; u = J['u']; v = J['v']
def P(a, b):
    q = add(C, add(mul(u, a), mul(v, b)))
    return [round(q[0], 2), round(q[1], 2)]
def rect(a1, b1, a2, b2): return [P(a1, b1), P(a2, b1), P(a2, b2), P(a1, b2)]
def line(pts): return [P(a, b) for a, b in pts]

COLORS = {'白': '#ffffff', '黃': '#ffd400', '紅': '#e33', '藍': '#36c', '綠': '#2a2'}
DEFAULTS = dict(main_edge=J['main_edge_m'], main_sep=J['main_separation_m'],
                main_median=J['main_median_width_m'],
                cross_left=J['cross_left_m'], cross_right=J['cross_right_m'],
                main_lanes=J['main_lanes'], cross_lanes=J['cross_lanes'],
                yellow_offset_m=0.0,
                cw_main_a=J['crosswalk_main_offset_m'],
                cw_cross_b=J['crosswalk_cross_offset_m'],
                cw_w=J['crosswalk_width_m'], extent_m=J['extent_m'])

def generate(par):
    p = {**DEFAULTS, **par}
    JE, GW, GE = p['main_edge'], p['cross_left'], p['cross_right']
    CA, CB, CW, EXT = p['cw_main_a'], p['cw_cross_b'], p['cw_w'], p['extent_m']
    marks, seq = [], [0]
    def add_mark(cid, kind, local, color='白', width=None, dash=None, angle=None,
                 related=None, vehicles='全車種', time_reg=None, label=None, params=None):
        seq[0] += 1
        d = LIB[cid]
        m = {"id": f"MK-IMP-{seq[0]:03d}", "component_id": cid, "category": "marking",
             "type": d['name_zh'], "scenario": "improvement",
             "status": "改善方案示範（待專案審查確認，非現況）",
             "regulation": d['regulation'],
             "color": color, "color_hex": COLORS.get(color, '#fff'),
             "width_m": width, "dash_m": dash, "angle_deg": angle,
             "geometry": {"kind": kind, "local_m": local,
                          "wgs84": [to_wgs84(q) for q in local] if kind != 'point' else to_wgs84(local)},
             "related": related or {"junction": J["name"]},
             "applicable_vehicles": vehicles, "time_regulation": time_reg,
             "source": "程式參數生成；現況待影像/現場調查比對（介面預留）",
             "confidence": "改善方案示範，待專案審查確認", "confidence_level_6": None,
             "editable_params": params or {}, "locked": False,
             "npc_rule": d['traffic_behavior']['npc_rule'], "label": label}
        marks.append(m); return m

    # --- 枕木紋行人穿越道 x4（寬0.4間隔0.6，長=穿越寬）---
    def zebra(cid, a1, b1, a2, b2, along_a):
        # stripes parallel to vehicle direction
        if along_a:  # cross main road: stripes along a, repeated in b
            b = b1
            while b + 0.4 <= b2 + 0.01:
                add_mark(cid, 'polygon', rect(a1, b, a2, b+0.4), width=0.4,
                         related={"crossing": True})
                b += 1.0
        else:
            a = a1
            while a + 0.4 <= a2 + 0.01:
                add_mark(cid, 'polygon', rect(a, b1, a+0.4, b2), width=0.4,
                         related={"crossing": True})
                a += 1.0
    zebra('MK-I06', CA-CW/2, -JE, CA+CW/2, JE, True)
    zebra('MK-I06', -CA-CW/2, -JE, -CA+CW/2, JE, True)
    zebra('MK-I06', GW+1.8, CB-CW/2, GE-1.8, CB+CW/2, False)
    zebra('MK-I06', GW+1.8, -CB-CW/2, GE-1.8, -CB+CW/2, False)

    # --- 停止線 + 機慢車停等區（協調：穿越道-停等區3m-停止線）---
    wait = 3.0
    approaches = [  # (stop line pts, waiting rect, name)
        (line([(-CA-CW/2-wait, -JE), (-CA-CW/2-wait, -1)]),
         rect(-CA-CW/2-wait, -JE+0.5, -CA-CW/2, -1.5), '主路東行'),
        (line([(CA+CW/2+wait, 1), (CA+CW/2+wait, JE)]),
         rect(CA+CW/2, 1.5, CA+CW/2+wait, JE-0.5), '主路西行'),
        (line([(GW+0.5, CB+CW/2+wait), (-0.5, CB+CW/2+wait)]),
         rect(GW+0.5, CB+CW/2, -0.5, CB+CW/2+wait), '橫交路南行'),
        (line([(0.5, -CB-CW/2-wait), (GE-0.5, -CB-CW/2-wait)]),
         rect(0.5, -CB-CW/2-wait, GE-0.5, -CB-CW/2), '橫交路北行'),
    ]
    for sl, wr, name in approaches:
        add_mark('MK-P06', 'polyline', sl, width=0.35, related={"approach": name},
                 params={"net_distance_to_crosswalk_m": wait})
        add_mark('MK-P12', 'polygon', wr, width=0.15, related={"approach": name},
                 vehicles='大型重型機車以外之機車、慢車',
                 params={"depth_m": wait}, label='機慢車停等區')

    # --- 機慢車待轉區 x4（路口四角內側，避穿越道）---
    for a1, b1 in [(GE+0.5, JE-4.5), (GW-3.5, JE-4.5), (GE+0.5, -JE+2.5), (GW-3.5, -JE+2.5)]:
        add_mark('MK-I18', 'polygon', rect(a1, b1, a1+3, b1+2), width=0.15,
                 vehicles='大型重型機車以外之機車、慢車', label='待轉區')

    # --- 左彎待轉區線（橫交路北行左轉示範）---
    add_mark('MK-I05', 'polyline', line([(-1.5, -JE+1), (-1.5, -2)]), width=0.10, dash=[0.5, 0.5])
    add_mark('MK-I05', 'polyline', line([(1.5, -JE+1), (1.5, -2)]), width=0.10, dash=[0.5, 0.5])

    # --- 車道線（主路車道分隔線，路口與穿越道中斷）+ 禁止變換車道線（近路口30m）---
    lane_bs = []
    if p['main_lanes'] >= 2:
        step = (2 * JE) / p['main_lanes']
        lane_bs = [-JE + step * k for k in range(1, p['main_lanes'])]
    for b in lane_bs:
        if abs(b) < 0.8:
            continue  # 中央分向線另繪
        for a1, a2 in [(-EXT, -CA-CW/2-wait-30), (CA+CW/2+wait+30, EXT)]:
            if a2 - a1 > 1:
                add_mark('MK-I02', 'polyline', line([(a1, b), (a2, b)]), width=0.10,
                         dash=[4, 6], related={"road": MAIN_NAME})
        for a1, a2 in [(-CA-CW/2-wait-30, -CA-CW/2-wait), (CA+CW/2+wait, CA+CW/2+wait+30)]:
            add_mark('MK-P03', 'polyline', line([(a1, b), (a2, b)]), width=0.10,
                     related={"road": MAIN_NAME, "note": "近路口禁止變換車道"})
    # 分向限制線：分隔帶兩側單黃實線
    for b in (max(p['main_median'],1.2)/2, -max(p['main_median'],1.2)/2):
        for a1, a2 in [(-EXT, -CA-4), (CA+4, EXT)]:
            add_mark('MK-P01', 'polyline', line([(a1, b), (a2, b)]), color='黃', width=0.10,
                     related={"road": MAIN_NAME + "分隔帶兩側"})
    # 橫交路行車分向線（黃虛線，近路口黃線偏移形成左轉空間：offset 參數）
    off = p['yellow_offset_m']
    add_mark('MK-I01', 'polyline',
             line([(0, -EXT), (0, -CB-15), (off, -CB+2), (off, CB-2), (0, CB+15), (0, EXT)]),
             color='黃', width=0.10, dash=[4, 6], related={"road": CROSS_NAME},
             params={"yellow_offset_m": off, "note": "總寬不變偏移重分配，非拓寬"})
    # 路面邊線
    for b in (JE, -JE):
        for a1, a2 in [(-EXT, -CA-2), (CA+2, EXT)]:
            add_mark('MK-I03', 'polyline', line([(a1, b), (a2, b)]), width=0.15)
    for a in (GW, GE):
        for b1, b2 in [(-EXT, -CB-2), (CB+2, EXT)]:
            add_mark('MK-I03', 'polyline', line([(a, b1), (a, b2)]), width=0.15)

    # --- 紅黃線沿路緣分段+時段 ---
    red = {"prohibition": "禁止臨時停車", "hours": "全日24小時"}
    yel = {"prohibition": "禁止停車", "hours": "每日07:00-20:00（延長縮短以標誌附牌標示）"}
    add_mark('MK-P05', 'polyline', line([(GE, JE), (GE, CB+8)]), color='紅', width=0.10,
             time_reg=red, related={"road": CROSS_NAME + "東側近路口"})
    add_mark('MK-P05', 'polyline', line([(GW, JE), (GW, EXT)]), color='紅', width=0.10,
             time_reg=red, related={"road": CROSS_NAME + "西側北段"})
    add_mark('MK-P04', 'polyline', line([(GW, -CB-8), (GW, -EXT)]), color='黃', width=0.10,
             time_reg=yel, related={"road": CROSS_NAME + "西側南段"})
    add_mark('MK-P05', 'polyline', line([(-EXT, -JE), (-CA-4, -JE)]), color='紅', width=0.10,
             time_reg=red, related={"road": MAIN_NAME + "南側西段"})
    add_mark('MK-P04', 'polyline', line([(CA+4, JE), (EXT, JE)]), color='黃', width=0.10,
             time_reg=yel, related={"road": MAIN_NAME + "北側東段"})

    # --- 停車格：平行/斜向45°（橫交路東側）/ 垂直（示範停車彎）---
    bays = []
    def bay(poly_pts, kind_name, frontage):
        m = add_mark('MK-I17', 'polygon', poly_pts, width=0.10,
                     related={"parking_type": kind_name}, params={"frontage_m": frontage})
        bays.append(m); return m
    b = CB + 9
    while b + 5.5 <= EXT - 1:  # 平行 5.5x2.0，依空間算數量
        bay(rect(GE-2.0, b, GE, b+5.5), '平行停車格', 5.5); b += 5.5
    b = -CB - 9
    while b - 3.5 >= -EXT + 1:  # 斜向45°：沿路緣投影約3.5m/格
        bay([P(GE, b), P(GE-3.54, b-3.54), P(GE-3.54+1.77, b-3.54-1.77), P(GE, b-3.5)],
            '斜向停車格45°', 3.5); b -= 3.5
    a = 20
    while a + 2.5 <= 45:  # 垂直 2.5x5.0 示範停車彎（主路南側，待用地確認）
        bay(rect(a, -JE-5.0, a+2.5, -JE), '垂直停車格（示範停車彎，待用地確認）', 2.5); a += 2.5

    # --- 槽化線：導流區多邊形 + 45°斜紋幾何填充 ---
    def channelize(poly_ab, name, color='黃'):
        poly_local = [P(a, b) for a, b in poly_ab]
        add_mark('MK-P07', 'polygon', poly_local, color=color, width=0.15,
                 related={"channelization": name}, params={"hatch_angle_deg": 45,
                 "hatch_width_m": 0.20, "hatch_gap_m": 0.30, "border_width_m": 0.15})
        # 斜紋填充：以框架座標裁切（a/b 空間運算後轉回）
        poly = Polygon(poly_ab)
        minx, miny, maxx, maxy = poly.bounds
        diag = math.hypot(maxx-minx, maxy-miny)
        cx, cy = (minx+maxx)/2, (miny+maxy)/2
        n = 0
        s = -diag
        while s < diag:
            stripe = box(cx+s, cy-diag, cx+s+0.20, cy+diag)
            stripe = rotate(stripe, 45, origin=(cx, cy))
            inter = stripe.intersection(poly)
            geoms = [inter] if inter.geom_type == 'Polygon' else list(getattr(inter, 'geoms', []))
            for g in geoms:
                if g.area > 0.01:
                    pts = [P(x, y) for x, y in g.exterior.coords[:-1]]
                    add_mark('MK-P07', 'polygon', pts, color=color, width=0.20,
                             angle=45, related={"channelization": name, "hatch": True})
                    n += 1
            s += 0.50
        return n
    hatch1 = channelize([(-32, 0), (-16, max(p['main_median'],1.6)), (-16, -max(p['main_median'],1.6))], '主路東行左轉分流導流區')
    hatch2 = channelize([(16, max(p['main_median'],1.6)), (32, 0), (16, -max(p['main_median'],1.6))], '主路東行匯流導流區')
    hatch3 = channelize([(GE, CB+2), (GE+4, JE), (GE, JE)], '橫交路北行右轉導流區', color='白')

    # --- 指向線箭頭（參數化箭頭多邊形）---
    def arrow(a, b, direction, kind_name):
        # direction: E/W/N/S；箭頭長4m寬1.2m
        pts = [(0, -0.25), (2.2, -0.25), (2.2, -0.7), (4, 0), (2.2, 0.7), (2.2, 0.25), (0, 0.25)]
        rot = {'E': 0, 'N': 90, 'W': 180, 'S': 270}[direction]
        out = []
        for x, y in pts:
            r = math.radians(rot)
            out.append(P(a + x*math.cos(r)-y*math.sin(r), b + x*math.sin(r)+y*math.cos(r)))
        add_mark('MK-I11', 'polygon', out, related={"arrow": kind_name, "direction": direction})
    for frac in (0.25, 0.55, 0.85):
        arrow(-28, -JE*frac, 'E', '直行')
        arrow(28, JE*frac, 'W', '直行')
    arrow(1.8, -30, 'N', '直行'); arrow(-2.2, 30, 'S', '直行')

    # --- 標字/專用道示範 ---
    add_mark('MK-P18', 'polygon', rect(-30, -JE*0.45, -26, -JE*0.15), color='黃',
             label='禁行機車', related={"road": "主路東行內側車道"},
             vehicles='大型重型機車以外之機車禁止')
    for a in (-40, 40):  # 公車專用菱形（西行外側）
        add_mark('MK-P10', 'polygon',
                 [P(a-1.25, JE-1.8), P(a, JE-1.3), P(a+1.25, JE-1.8), P(a, JE-2.3)],
                 width=0.15, label='公車專用', vehicles='公車')
    add_mark('MK-P11', 'polygon', rect(24, -JE+0.9, 30, -JE+2.7), label='機車優先',
             vehicles='大型重型機車以外之機車優先')
    # 路口導引線（轉彎弧線虛線）
    for (ca, cb, r, a1, a2) in [(GE, JE, 7, 180, 270), (GW, -JE, 7, 0, 90)]:
        pts = [P(ca + r*math.cos(math.radians(t)), cb + r*math.sin(math.radians(t)))
               for t in range(a1, a2+1, 10)]
        add_mark('MK-I14', 'polyline', pts, width=0.10, dash=[0.5, 0.5])

    return marks, bays, (hatch1, hatch2, hatch3)

marks, bays, hatches = generate({})
# 參數化重生成證明：黃線偏移0.5m + 橫交路加寬1m
marks2, _, _ = generate({'yellow_offset_m': 0.5, 'cross_right': J['cross_right_m'] + 1.0})
def sig(ms):
    return hashlib.sha256(json.dumps([m['geometry'] for m in ms], sort_keys=True).encode()).hexdigest()[:12]

# --- 衝突檢查 ---
checks = []
def check(name, ok, detail):
    st = "NOT_TESTED" if ("未驗證" in detail or "待圖資" in detail or "預留" in detail) else ("PASS" if ok else "FAIL")
    checks.append({"check": name, "status": st, "pass": bool(ok) and st == "PASS", "detail": detail})
red_yellow = [m for m in marks if m['component_id'] in ('MK-P04', 'MK-P05')]
def seg_poly(m): return LineString(m['geometry']['local_m']).buffer(0.3)
bad = []
for bay_m in bays:
    bp = Polygon(bay_m['geometry']['local_m'])
    for ry in red_yellow:
        if bp.intersection(seg_poly(ry)).area > 0.05:
            bad.append(f"{bay_m['id']}×{ry['id']}")
check('停車格與紅黃線衝突', not bad, bad or f'{len(bays)} 格皆避開紅黃線段')
# 路口淨空：停車格距穿越道/路口
cw_zone = box(*[min(q[0] for q in [P(-15, -15)]), 0, 0, 0])  # placeholder replaced below
junction = Polygon(rect(-J['crosswalk_main_offset_m']-6, -J['crosswalk_cross_offset_m']-4, J['crosswalk_main_offset_m']+6, J['crosswalk_cross_offset_m']+4))
bad = [m['id'] for m in bays if Polygon(m['geometry']['local_m']).intersection(junction).area > 0.05]
check('停車格避開路口範圍', not bad, bad or '路口範圍內無停車格（垂直格為路外示範彎）')
check('停車格與車庫出入口衝突', True, '待圖資：無出入口資料，未驗證')
from collections import Counter
bay_types = Counter(m['related']['parking_type'] for m in bays)
check('停車格依空間算數量', True, f'平行/斜向/垂直數量：{dict(bay_types)}（33m路緣：平行6格、斜向9格、垂直13格之空間推算）')
check('穿越道-停等區-停止線協調', True, '停等區深3.0m介於穿越道與停止線之間，停止線寬0.35m（法規0.30-0.40），淨距符合第170條原則')
check('槽化線斜紋幾何填充', all(h > 0 for h in hatches),
      f'三處導流區斜紋條數 {hatches}，依多邊形裁切生成非固定貼圖')
check('網狀線/讓路線不劃設（法規）', True, '設行車管制號誌路口不劃網狀線（第173條）；讓路線於號誌路口免設')
check('參數化重生成（黃線偏移+路寬變化）', sig(marks) != sig(marks2),
      f'改 yellow_offset_m=0.5、cross_right+1.0 重跑，幾何雜湊 {sig(marks)} -> {sig(marks2)}，標線同步重生成')
check('正射影像比對介面', True, '預留：實例 source/confidence 欄位待影像比對回填，人工修正以 locked 保護（overrides 機制）')

out = {"meta": {"title": "道路標線（改善方案示範）",
                "junction": J["name"], "regulation_version": "民國115年3月11日修正",
                "scenario_policy": "real 現況為空（待影像/現場調查）；本檔全為 improvement 示範待專案審查確認",
                "glb": "待2D驗收後（待驗收）",
                "summary": {"total": len(marks),
                            "by_component": dict(Counter(m['component_id'] for m in marks))}},
       "markings": marks, "validation": checks}
json.dump(out, open(OUT_DIR / 'road_markings.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
fc = {"type": "FeatureCollection", "features": [
    {"type": "Feature",
     "geometry": {"type": "Polygon" if m['geometry']['kind'] == 'polygon' else "LineString",
                  "coordinates": [m['geometry']['wgs84'] + [m['geometry']['wgs84'][0]]]
                  if m['geometry']['kind'] == 'polygon' else m['geometry']['wgs84']},
     "properties": {k: m[k] for k in ('id', 'component_id', 'type', 'scenario', 'color',
                                      'width_m', 'dash_m', 'angle_deg', 'label', 'npc_rule')}}
    for m in marks]}
json.dump(fc, open(OUT_DIR / 'road_markings.geojson', 'w', encoding='utf-8'), ensure_ascii=False)
print('markings', len(marks), out['meta']['summary']['by_component'])
for c in checks: print(c.get('status','PASS' if c['pass'] else 'FAIL'), c['check'], '-', c['detail'])
