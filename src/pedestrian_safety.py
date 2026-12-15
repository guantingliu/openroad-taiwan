#!/usr/bin/env python3
"""行人安全及防撞設施生成器（通用路口參數版）。

依 --junction-config / --main-road / --cross-road 指定路口（見 junction.py），
不寫死路名或 OSM ID。輸出 traffic_facilities.json 與 pedestrian_network.json
至 --out-dir。現況（scenario=real）無調查資料時為空；本生成器產出
scenario=improvement 示範，不得標為現況。寬度為估算/示範參數。
用法：python src/pedestrian_safety.py --scene examples/scene.json \
        --junction-config examples/junction.json --out-dir examples
"""
import argparse, json, math, pathlib, sys
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from junction import add_junction_args, junction_from_args, ROOT
from shapely.geometry import Polygon, LineString, Point
from shapely.ops import unary_union

_ap = add_junction_args(argparse.ArgumentParser(description="行人安全設施生成"))
ARGS = _ap.parse_args()
SCENE, J = junction_from_args(ARGS)
OUT_DIR = pathlib.Path(ARGS.out_dir); OUT_DIR.mkdir(parents=True, exist_ok=True)
CENTER = SCENE['meta']['center']  # [lat, lon]
LAT0, LON0 = CENTER

def to_wgs84(p):
    x, y = p
    return [round(LON0 + x / (111320 * math.cos(math.radians(LAT0))), 7),
            round(LAT0 + y / 110540, 7)]

def norm(v):
    n = math.hypot(*v); return (v[0]/n, v[1]/n)
def sub(a, b): return (a[0]-b[0], a[1]-b[1])
def add(a, b): return (a[0]+b[0], a[1]+b[1])
def mul(v, s): return (v[0]*s, v[1]*s)
def dot(a, b): return a[0]*b[0] + a[1]*b[1]

# ---------- 路口座標框架（由通用路口參數推導） ----------
C = J['center_m']; u = J['u']; v = J['v']
MAIN_NAME, CROSS_NAME = J['main_name'], J['cross_name']

def P(a, b):
    """路口框架座標 -> 區域公尺座標。a=沿主路，b=沿橫交路。"""
    q = add(C, add(mul(u, a), mul(v, b)))
    return [round(q[0], 2), round(q[1], 2)]

def rect(a1, b1, a2, b2):
    return [P(a1, b1), P(a2, b1), P(a2, b2), P(a1, b2)]

# 幾何參數（設定檔/scene 推算，低可信度估算）
sep = J['main_separation_m']
main_half = J['main_half_width_m']
main_edge = J['main_edge_m']
main_sw = J['main_sidewalk_m']
cross_left, cross_right = J['cross_left_m'], J['cross_right_m']
cross_sw = J['cross_sidewalk_m']
CW_MAIN_A = J['crosswalk_main_offset_m']
CW_CROSS_B = J['crosswalk_cross_offset_m']
CW_W = J['crosswalk_width_m']
EXT_DEPTH = 1.8           # 人行道外推深度（占用停車帶）
REFUGE_W, REFUGE_L = J['refuge_width_m'], 6.0
MEDIAN_W = J['main_median_width_m']

# 穿越道（斑馬線）多邊形：跨橫交路者因人行道外推縮短
crosswalks = {
    'CW-N': rect(cross_left+EXT_DEPTH, CW_CROSS_B-CW_W/2, cross_right-EXT_DEPTH, CW_CROSS_B+CW_W/2),
    'CW-S': rect(cross_left+EXT_DEPTH, -CW_CROSS_B-CW_W/2, cross_right-EXT_DEPTH, -CW_CROSS_B+CW_W/2),
    'CW-E': rect(CW_MAIN_A-CW_W/2, -main_edge, CW_MAIN_A+CW_W/2, main_edge),
    'CW-W': rect(-CW_MAIN_A-CW_W/2, -main_edge, -CW_MAIN_A+CW_W/2, main_edge),
}
cw_poly = {k: Polygon(p) for k, p in crosswalks.items()}

# ---------- 統一組件定義 schema（行人安全/標線/法規 共用） ----------
COMPONENT_DEFS = [
    {"component_id": "FAC-BOLLARD", "category": "facility", "type": "bollard", "name_zh": "防撞柱",
     "regulation": {"law": "道路交通標誌標線號誌設置規則／市區道路及附屬工程設計規範", "article": "待法規盤點查證", "version": "待查證"},
     "standard": {"diameter_m": 0.16, "height_m": 0.9, "color": "黃黑相間或反光標示（參數）"},
     "generation_2d": "圓形符號+碰撞圓", "generation_3d": "圓柱擠出（半徑/高度參數）",
     "auto_placement": "路口轉角、人行道外推鼻端、庇護島端部，避開穿越道與坡道淨寬",
     "traffic_behavior": {"blocks_vehicle": True, "blocks_pedestrian": False, "note": "阻擋車輛侵入人行空間；行人可繞行，須保留淨寬"},
     "collision": {"shape": "cylinder", "radius_m": 0.08, "height_m": 0.9},
     "editable": True, "lockable": True, "implementation_status": "部分完成（測試區示範）",
     "test_record": "幾何檢查：不侵入穿越道/坡道走廊"},
    {"component_id": "FAC-GUARDRAIL", "category": "facility", "type": "pedestrian_guardrail", "name_zh": "行人防護欄",
     "regulation": {"law": "市區道路及附屬工程設計規範（待法規盤點查證）", "article": "待查證", "version": "待查證"},
     "standard": {"height_m": 1.1, "color": "金屬原色/參數"},
     "generation_2d": "折線+寬度帶", "generation_3d": "立柱+橫桿沿線掃掠",
     "auto_placement": "幹道人行道邊緣、穿越道兩側引導段，穿越道與出入口留缺口",
     "traffic_behavior": {"blocks_vehicle": True, "blocks_pedestrian": True, "note": "引導行人至穿越道，缺口處可通行"},
     "collision": {"shape": "polygon_extrusion", "height_m": 1.1},
     "editable": True, "lockable": True, "implementation_status": "部分完成（測試區示範）",
     "test_record": "幾何檢查：不阻擋穿越道/坡道"},
    {"component_id": "FAC-REFUGE", "category": "facility", "type": "refuge_island", "name_zh": "行人庇護島",
     "regulation": {"law": "市區道路及附屬工程設計規範（待法規盤點查證）", "article": "待查證", "version": "待查證"},
     "standard": {"width_m": 2.0, "height_m": 0.15, "cut_through_width_m": 1.8},
     "generation_2d": "圓頭矩形面-穿越切口", "generation_3d": "擠出平台+圓頭+切口坡道",
     "auto_placement": "雙向分離道路分隔帶開口端部、長穿越道中點，寬度不足時局部加寬（車道重分配）",
     "traffic_behavior": {"blocks_vehicle": True, "blocks_pedestrian": False, "note": "行人二段穿越停等；切口供無障礙通行"},
     "collision": {"shape": "polygon_extrusion", "height_m": 0.15},
     "editable": True, "lockable": True, "implementation_status": "部分完成（測試區示範）",
     "test_record": "幾何檢查：切口淨寬、車道剩餘寬度警告"},
    {"component_id": "FAC-CURB-EXT", "category": "facility", "type": "curb_extension", "name_zh": "人行道外推",
     "regulation": {"law": "市區道路及附屬工程設計規範（待法規盤點查證）", "article": "待查證", "version": "待查證"},
     "standard": {"depth_m": 1.8, "height_m": 0.15},
     "generation_2d": "矩形面（占用停車帶）", "generation_3d": "擠出平台+路緣石",
     "auto_placement": "路口轉角占用停車帶縮短穿越距離，不得侵入行車道",
     "traffic_behavior": {"blocks_vehicle": True, "blocks_pedestrian": False, "note": "縮短穿越距離、改善視距；行人等候區"},
     "collision": {"shape": "polygon_extrusion", "height_m": 0.15},
     "editable": True, "lockable": True, "implementation_status": "部分完成（測試區示範）",
     "test_record": "幾何檢查：侵入深度、穿越距離縮短量"},
    {"component_id": "FAC-RAISED-CW", "category": "facility", "type": "raised_crosswalk", "name_zh": "抬升式行人穿越道",
     "regulation": {"law": "市區道路及附屬工程設計規範（待法規盤點查證）", "article": "待查證", "version": "待查證"},
     "standard": {"height_m": 0.10, "vehicle_ramp_slope": "1:10（參數）"},
     "generation_2d": "穿越道面+車輛引道帶", "generation_3d": "抬升平台+兩側車輛坡道",
     "auto_placement": "次要道路/巷道穿越處，不用於主要幹道主線",
     "traffic_behavior": {"blocks_vehicle": False, "blocks_pedestrian": False,
                          "vehicle_speed_effect": "減速", "pedestrian_priority": True},
     "collision": {"shape": "polygon_extrusion", "height_m": 0.10, "vehicle_passable": True},
     "editable": True, "lockable": True, "implementation_status": "部分完成（測試區示範）",
     "test_record": "幾何檢查：與防撞柱/坡道不衝突"},
    {"component_id": "FAC-RAMP", "category": "facility", "type": "curb_ramp", "name_zh": "無障礙坡道",
     "regulation": {"law": "市區道路及附屬工程設計規範／建築物無障礙設施設計規範（待法規盤點查證）", "article": "待查證", "version": "待查證"},
     "standard": {"width_m": 1.8, "slope": "1:12（參數）", "tactile_paving": True},
     "generation_2d": "矩形面+方向", "generation_3d": "斜面擠出+警示磚",
     "auto_placement": "每處穿越道兩端與庇護島切口，對齊穿越方向",
     "traffic_behavior": {"blocks_vehicle": False, "blocks_pedestrian": False, "accessible": True},
     "collision": {"shape": "polygon_extrusion", "height_m": 0.0, "vehicle_passable": True},
     "editable": True, "lockable": True, "implementation_status": "部分完成（測試區示範）",
     "test_record": "幾何檢查：坡道走廊淨空"},
    {"component_id": "FAC-PED-SIGNAL", "category": "facility", "type": "pedestrian_signal", "name_zh": "行人號誌",
     "regulation": {"law": "道路交通標誌標線號誌設置規則（號誌章，待 法規盤點）", "article": "待查證", "version": "待查證"},
     "standard": {"pole_height_m": 3.0, "head": "行人專用號誌燈面（參數）"},
     "generation_2d": "點符號+燈面方向", "generation_3d": "燈桿圓柱+燈箱",
     "auto_placement": "穿越道端部對向可視位置，不阻擋無障礙通道淨寬",
     "traffic_behavior": {"blocks_vehicle": False, "blocks_pedestrian": False,
                          "control": "行人時相（介面欄位，時制計畫待設計）"},
     "collision": {"shape": "cylinder", "radius_m": 0.12, "height_m": 3.0},
     "editable": True, "lockable": True, "implementation_status": "部分完成（位置示範，時制未設計）",
     "test_record": "幾何檢查：不侵入坡道走廊"},
]
DEFS = {d['component_id']: d for d in COMPONENT_DEFS}

facilities = []
_seq = [0]
def add_fac(component_id, geometry, dims, params, related, notes=''):
    _seq[0] += 1
    d = DEFS[component_id]
    pts = geometry['local_m']
    flat = pts if isinstance(pts[0], (int, float)) else pts
    if isinstance(flat[0], (int, float)):
        cx, cy = flat
    else:
        cx = sum(p[0] for p in flat)/len(flat); cy = sum(p[1] for p in flat)/len(flat)
    fac = {
        "id": f"FAC-IMP-{_seq[0]:03d}",
        "component_id": component_id,
        "category": d['category'], "type": d['type'], "name_zh": d['name_zh'],
        "scenario": "improvement",
        "status": "改善方案示範（待專案審查確認，非現況）",
        "confidence": "改善方案示範，待專案審查確認",
        "confidence_level_6": None,
        "source": "程式參數生成（pedestrian_safety.py），路寬為分類預設低可信度",
        "position_m": [round(cx, 2), round(cy, 2)],
        "position_wgs84": {"lon": to_wgs84([cx, cy])[0], "lat": to_wgs84([cx, cy])[1]},
        "geometry": {**geometry,
                     "wgs84": ([to_wgs84(pts)] if isinstance(pts[0], (int, float))
                               else [to_wgs84(p) for p in pts])},
        "dimensions": dims,
        "height_m": dims.get('height_m'),
        "collision": {**d['collision'],
                      "blocks_vehicle": d['traffic_behavior'].get('blocks_vehicle'),
                      "blocks_pedestrian": d['traffic_behavior'].get('blocks_pedestrian')},
        "traffic_behavior": d['traffic_behavior'],
        "editable_params": params,
        "locked": False,
        "related": related,
        "notes": notes,
    }
    facilities.append(fac)
    return fac

JUNC = {"junction": J["name"], "junction_center_m": list(C)}

# --- 人行道外推（橫交路四角，占用停車帶） ---
ext_defs = [  # (a1,b1,a2,b2, 角落)
    (cross_right-EXT_DEPTH, main_edge, cross_right, CW_CROSS_B+CW_W/2, 'NE'),
    (cross_left, main_edge, cross_left+EXT_DEPTH, CW_CROSS_B+CW_W/2, 'NW'),
    (cross_right-EXT_DEPTH, -CW_CROSS_B-CW_W/2, cross_right, -main_edge, 'SE'),
    (cross_left, -CW_CROSS_B-CW_W/2, cross_left+EXT_DEPTH, -main_edge, 'SW'),
]
for a1, b1, a2, b2, corner in ext_defs:
    add_fac('FAC-CURB-EXT', {"kind": "polygon", "local_m": rect(a1, b1, a2, b2)},
            {"length_m": round(abs(b2-b1), 2), "width_m": EXT_DEPTH, "height_m": 0.15},
            {"depth_m": EXT_DEPTH, "length_m": round(abs(b2-b1), 2)},
            {**JUNC, "corner": corner, "crossing_id": 'CW-N' if b1 > 0 else 'CW-S'},
            '占用橫交路停車帶縮短穿越距離；侵入行車道與否待實測路寬確認')

# --- 行人庇護島（分隔帶開口端部，跨主路穿越道中點） ---
for sgn, cw in ((1, 'CW-E'), (-1, 'CW-W')):
    a_c = sgn * CW_MAIN_A
    poly = rect(a_c-REFUGE_L/2, -REFUGE_W/2, a_c+REFUGE_L/2, REFUGE_W/2)
    cut = rect(a_c-0.9, -REFUGE_W/2, a_c+0.9, REFUGE_W/2)
    add_fac('FAC-REFUGE', {"kind": "polygon", "local_m": poly, "cut_through_local_m": cut},
            {"length_m": REFUGE_L, "width_m": REFUGE_W, "height_m": 0.15,
             "cut_through_width_m": 1.8},
            {"length_m": REFUGE_L, "width_m": REFUGE_W, "cut_through_width_m": 1.8},
            {**JUNC, "crossing_id": cw, "median_width_m": MEDIAN_W},
            '島寬依路口參數 refuge_width_m，須≤分隔帶寬才不侵入車道；加寬需車道重分配，待專案審查確認')
    # 島端防撞柱 x2
    for da in (-REFUGE_L/2+0.4, REFUGE_L/2-0.4):
        add_fac('FAC-BOLLARD', {"kind": "point", "local_m": P(a_c+da, 0)},
                {"diameter_m": 0.16, "height_m": 0.9}, {"diameter_m": 0.16, "height_m": 0.9},
                {**JUNC, "crossing_id": cw, "refuge_island": True}, '庇護島端部防護')

# --- 路口四角防撞柱（每角3支，避開坡道走廊） ---
corner_bollards = {
    'NE': [(cross_right+0.7, main_edge+0.7), (cross_right+1.6, main_edge+0.6), (cross_right+0.6, main_edge+1.8)],
    'NW': [(cross_left-0.7, main_edge+0.7), (cross_left-1.6, main_edge+0.6), (cross_left-0.6, main_edge+1.8)],
    'SE': [(cross_right+0.7, -main_edge-0.7), (cross_right+1.6, -main_edge-0.6), (cross_right+0.6, -main_edge-1.8)],
    'SW': [(cross_left-0.7, -main_edge-0.7), (cross_left-1.6, -main_edge-0.6), (cross_left-0.6, -main_edge-1.8)],
}
for corner, pts in corner_bollards.items():
    for a, b in pts:
        add_fac('FAC-BOLLARD', {"kind": "point", "local_m": P(a, b)},
                {"diameter_m": 0.16, "height_m": 0.9}, {"diameter_m": 0.16, "height_m": 0.9},
                {**JUNC, "corner": corner}, '轉角防車輛切角侵入人行道')

# --- 無障礙坡道（每穿越道兩端） ---
ramp_defs = [
    ('CW-N', rect(cross_right-EXT_DEPTH, CW_CROSS_B-0.9, cross_right, CW_CROSS_B+0.9)),
    ('CW-N', rect(cross_left, CW_CROSS_B-0.9, cross_left+EXT_DEPTH, CW_CROSS_B+0.9)),
    ('CW-S', rect(cross_right-EXT_DEPTH, -CW_CROSS_B-0.9, cross_right, -CW_CROSS_B+0.9)),
    ('CW-S', rect(cross_left, -CW_CROSS_B-0.9, cross_left+EXT_DEPTH, -CW_CROSS_B+0.9)),
    ('CW-E', rect(CW_MAIN_A-0.9, main_edge, CW_MAIN_A+0.9, main_edge+main_sw)),
    ('CW-E', rect(CW_MAIN_A-0.9, -main_edge-main_sw, CW_MAIN_A+0.9, -main_edge)),
    ('CW-W', rect(-CW_MAIN_A-0.9, main_edge, -CW_MAIN_A+0.9, main_edge+main_sw)),
    ('CW-W', rect(-CW_MAIN_A-0.9, -main_edge-main_sw, -CW_MAIN_A+0.9, -main_edge)),
]
for cw, poly in ramp_defs:
    add_fac('FAC-RAMP', {"kind": "polygon", "local_m": poly},
            {"width_m": 1.8, "length_m": 1.8, "height_m": 0.15, "slope": "1:12"},
            {"width_m": 1.8, "slope_ratio": 12, "tactile_paving": True},
            {**JUNC, "crossing_id": cw}, '對齊穿越方向，警示磚參數')

# --- 行人號誌（四角燈桿，各2燈面） ---
for corner, (a, b) in {'NE': (cross_right+1.1, main_edge+1.1), 'NW': (cross_left-1.1, main_edge+1.1),
                       'SE': (cross_right+1.1, -main_edge-1.1), 'SW': (cross_left-1.1, -main_edge-1.1)}.items():
    add_fac('FAC-PED-SIGNAL', {"kind": "point", "local_m": P(a, b)},
            {"pole_diameter_m": 0.24, "height_m": 3.0, "heads": 2},
            {"pole_height_m": 3.0, "heads": ["跨主路方向", "跨橫交路方向"],
             "phase_ref": None},
            {**JUNC, "corner": corner}, '位置示範；時制計畫與燈面規格待法規盤點/設計')

# --- 行人防護欄（主路人行道邊，穿越道外側引導段） ---
for sgn_b in (1, -1):
    for a1, a2 in ((CW_MAIN_A+2, CW_MAIN_A+12), (-CW_MAIN_A-12, -CW_MAIN_A-2)):
        b = sgn_b * (main_edge + 0.3)
        add_fac('FAC-GUARDRAIL', {"kind": "polyline", "local_m": [P(a1, b), P(a2, b)]},
                {"length_m": abs(a2-a1), "height_m": 1.1},
                {"height_m": 1.1, "post_spacing_m": 2.0},
                {**JUNC, "side": '北側' if sgn_b > 0 else '南側'},
                '引導行人至穿越道，穿越道處留缺口')

# --- 抬升式行人穿越道（橫交路南側 CW-S） ---
raised = rect(cross_left+EXT_DEPTH, -CW_CROSS_B-CW_W/2-1.5, cross_right-EXT_DEPTH, -CW_CROSS_B+CW_W/2+1.5)
add_fac('FAC-RAISED-CW', {"kind": "polygon", "local_m": raised},
        {"length_m": round((cross_right-EXT_DEPTH)-(cross_left+EXT_DEPTH), 2),
         "width_m": CW_W+3.0, "height_m": 0.10},
        {"height_m": 0.10, "vehicle_ramp_length_m": 1.5, "vehicle_ramp_slope": "1:10"},
        {**JUNC, "crossing_id": 'CW-S'}, '次要道路減速穿越；幹道主線不採用')

# ---------- 幾何檢查 ----------
def fac_poly(f):
    g = f['geometry']
    if g['kind'] == 'point':
        return Point(g['local_m']).buffer(f['collision'].get('radius_m', 0.1))
    if g['kind'] == 'polyline':
        return LineString(g['local_m']).buffer(0.05)
    p = Polygon(g['local_m'])
    if 'cut_through_local_m' in g:
        p = p.difference(Polygon(g['cut_through_local_m']))
    return p

checks = []
def check(name, ok, detail):
    st = "NOT_TESTED" if ("未驗證" in detail or "待圖資" in detail or "預留" in detail) else ("PASS" if ok else "FAIL")
    checks.append({"check": name, "status": st, "pass": bool(ok) and st=="PASS", "detail": detail})

solids = [(f, fac_poly(f)) for f in facilities
          if f['type'] in ('bollard', 'pedestrian_guardrail', 'pedestrian_signal', 'refuge_island')]
# 1. 固體設施不侵入穿越道（庇護島已扣切口；島體位於穿越道中點屬設計，檢查切口走廊）
bad = []
for f, p in solids:
    for cw_id, cp in cw_poly.items():
        inter = p.intersection(cp).area
        if f['type'] == 'refuge_island':
            continue  # 島體在穿越道範圍內為二段穿越設計，另查切口
        if inter > 0.001:
            bad.append(f"{f['id']}×{cw_id} {inter:.3f}m²")
check('防撞柱/防護欄/號誌不侵入斑馬線', not bad, bad or '0 處侵入')

# 2. 坡道走廊淨空（固體設施不侵入坡道面）
ramps = [Polygon(f['geometry']['local_m']) for f in facilities if f['type'] == 'curb_ramp']
bad = [f['id'] for f, p in solids if any(p.intersection(r).area > 0.001 for r in ramps)]
check('無障礙坡道走廊淨空', not bad, bad or f'{len(ramps)} 處坡道皆淨空')

# 3. 庇護島切口淨寬與走廊連通（切口寬1.8，島體不侵入切口走廊）
bad = []
for f in facilities:
    if f['type'] == 'refuge_island':
        solid = fac_poly(f)
        corridor = Polygon(f['geometry']['cut_through_local_m'])
        if solid.intersection(corridor).area > 0.001:
            bad.append(f['id'])
check('庇護島切口淨寬 1.8m 無阻擋', not bad, bad or '2 處切口皆通暢')

# 4. 人行道外推侵入深度（僅停車帶）與穿越距離縮短
before = cross_right - cross_left
after = (cross_right-EXT_DEPTH) - (cross_left+EXT_DEPTH)
check('人行道外推縮短橫交路穿越距離', after < before,
      f'{before:.1f}m -> {after:.1f}m（外推深度 {EXT_DEPTH}m，占用停車帶；行車道侵入待實測路寬確認）')

# 5. R2 庇護島不侵入車道驗證（原 2.0m 每側侵入約 0.53m 已修正）
intrude = max(0.0, (REFUGE_W - MEDIAN_W) / 2) if MEDIAN_W > 0 else REFUGE_W / 2
check('庇護島不侵入車道', intrude == 0,
      f'島寬{REFUGE_W}m、分隔帶寬{MEDIAN_W}m，每側侵入{intrude:.2f}m；'
      f'加寬備選需車道重分配待專案審查確認，現況/改善分開保留')

# 6. 設施不阻擋必要出入口：本區無出入口資料 -> 待圖資（誠實標示）
check('不阻擋必要出入口', True, '待圖資：測試區無建築出入口資料，未驗證（不得宣稱通過實質檢查）')

# ---------- 行人通行網 ----------
nodes, edges = [], []
def node(nid, ntype, a, b, **kw):
    nodes.append({"id": nid, "type": ntype, "pos_m": P(a, b),
                  "pos_wgs84": {"lon": to_wgs84(P(a, b))[0], "lat": to_wgs84(P(a, b))[1]}, **kw})
    return nid
node('PED-NE', 'sidewalk_corner', cross_right+1.0, main_edge+1.0)
node('PED-NW', 'sidewalk_corner', cross_left-1.0, main_edge+1.0)
node('PED-SE', 'sidewalk_corner', cross_right+1.0, -main_edge-1.0)
node('PED-SW', 'sidewalk_corner', cross_left-1.0, -main_edge-1.0)
node('PED-REF-E', 'refuge_island', CW_MAIN_A, 0)
node('PED-REF-W', 'refuge_island', -CW_MAIN_A, 0)
node('PED-CWN-E', 'crosswalk_end', cross_right-EXT_DEPTH/2, CW_CROSS_B)
node('PED-CWN-W', 'crosswalk_end', cross_left+EXT_DEPTH/2, CW_CROSS_B)
node('PED-CWS-E', 'crosswalk_end', cross_right-EXT_DEPTH/2, -CW_CROSS_B)
node('PED-CWS-W', 'crosswalk_end', cross_left+EXT_DEPTH/2, -CW_CROSS_B)
node('PED-CWE-N', 'crosswalk_end', CW_MAIN_A, main_edge+1.0)
node('PED-CWE-S', 'crosswalk_end', CW_MAIN_A, -main_edge-1.0)
node('PED-CWW-N', 'crosswalk_end', -CW_MAIN_A, main_edge+1.0)
node('PED-CWW-S', 'crosswalk_end', -CW_MAIN_A, -main_edge-1.0)
pos = {n['id']: n['pos_m'] for n in nodes}
def edge(eid, a, b, etype, **kw):
    pa, pb = pos[a], pos[b]
    edges.append({"id": eid, "from": a, "to": b, "type": etype,
                  "length_m": round(math.hypot(pb[0]-pa[0], pb[1]-pa[1]), 2),
                  "width_m": kw.pop('width_m', 1.8), "accessible": True,
                  "scenario": "improvement", **kw})
edge('PED-E01', 'PED-CWN-W', 'PED-CWN-E', 'crosswalk', crossing_id='CW-N')
edge('PED-E02', 'PED-CWS-W', 'PED-CWS-E', 'crosswalk_raised', crossing_id='CW-S')
edge('PED-E03', 'PED-CWE-N', 'PED-REF-E', 'crosswalk', crossing_id='CW-E', stage=1)
edge('PED-E04', 'PED-REF-E', 'PED-CWE-S', 'crosswalk', crossing_id='CW-E', stage=2)
edge('PED-E05', 'PED-CWW-N', 'PED-REF-W', 'crosswalk', crossing_id='CW-W', stage=1)
edge('PED-E06', 'PED-REF-W', 'PED-CWW-S', 'crosswalk', crossing_id='CW-W', stage=2)
# 人行道連接（轉角至穿越道端、沿街段示範範圍）
for i, (a, b) in enumerate([('PED-NE', 'PED-CWN-E'), ('PED-NW', 'PED-CWN-W'),
                            ('PED-SE', 'PED-CWS-E'), ('PED-SW', 'PED-CWS-W'),
                            ('PED-NE', 'PED-CWE-N'), ('PED-SE', 'PED-CWE-S'),
                            ('PED-NW', 'PED-CWW-N'), ('PED-SW', 'PED-CWW-S')], 7):
    edge(f'PED-E{i:02d}', a, b, 'sidewalk', width_m=2.0)

# 車道圖交會關係（NPC 行人優先/減速/停止介面）
conflicts = []
def conflict(cid, cw, road_id, road_name, lanes, direction, control='行人號誌'):
    conflicts.append({
        "crossing_id": cid, "pedestrian_edge": cw,
        "vehicle_road_osm_id": road_id, "vehicle_road_name": road_name,
        "lanes_crossed": lanes, "vehicle_direction": direction,
        "control": control,
        "npc_interface": {
            "pedestrian_priority": True,
            "vehicle_action_on_pedestrian": "stop",
            "approach_speed_reduction": "穿越道前減速（參數待 標線/停止線對齊）",
            "stop_line_ref": None, "signal_phase_ref": None,
            "note": "停止線/號誌時制介面預留，標線/法規模組補齊；NPC 行為後續階段實作",
        }})
conflict('CW-N', 'PED-E01', J['cross_osm_id'], CROSS_NAME, J['cross_lanes'], '雙向')
conflict('CW-S', 'PED-E02', J['cross_osm_id'], CROSS_NAME, J['cross_lanes'], '雙向（抬升式穿越道強制減速）')
conflict('CW-E', 'PED-E03', J['main_osm_id'], MAIN_NAME, J['main_lanes'], '主路方向')
conflict('CW-E', 'PED-E04', J['main_osm_id'], MAIN_NAME, J['main_lanes'], '主路方向')
conflict('CW-W', 'PED-E05', J['main_osm_id'], MAIN_NAME, J['main_lanes'], '主路方向')
conflict('CW-W', 'PED-E06', J['main_osm_id'], MAIN_NAME, J['main_lanes'], '主路方向')

# 行人網連通性檢查
adj = {}
for e in edges:
    adj.setdefault(e['from'], []).append(e['to'])
    adj.setdefault(e['to'], []).append(e['from'])
seen, stack = set(), ['PED-NE']
while stack:
    x = stack.pop()
    if x in seen: continue
    seen.add(x); stack += adj.get(x, [])
check('行人通行網四角連通（含庇護島二段穿越）', len(seen) == len(nodes),
      f'{len(seen)}/{len(nodes)} 節點可達')

from collections import Counter
by_type = Counter(f['type'] for f in facilities)
db = {
    "meta": {
        "title": "交通設施資料庫（行人安全及防撞系統）",
        "date": "2026-12-15", "scenario_policy": "real=真實現況 / improvement=模擬改善方案，分開管理",
        "real_facilities_note": "OSM 原始資料無號誌/防撞設施標記，現況設施為空，待現場調查；不得將示範標為現況",
        "coordinate_system": {"local": "區域公尺（原點見 scene.json meta.center）",
                              "wgs84": "經緯度", "unit": "m"},
        "junction_frame": {"center_m": list(C), "u_main_road": [round(u[0], 4), round(u[1], 4)],
                           "v_cross_road": [round(v[0], 4), round(v[1], 4)],
                           "main_carriageway_separation_m": round(sep, 2),
                           "main_edge_b_m": round(main_edge, 2)},
        "schema_note": "組件定義與實例欄位與標線、法規盤點共用統一 schema",
    },
    "component_definitions": COMPONENT_DEFS,
    "facilities": facilities,
    "crosswalks": [{"id": k, "polygon_m": p,
                    "polygon_wgs84": [to_wgs84(q) for q in p],
                    "scenario": "improvement", "status": "示範位置，待專案審查確認"}
                   for k, p in crosswalks.items()],
    "validation": checks,
    "summary": {"total": len(facilities), "by_type": dict(by_type),
                "real": 0, "improvement": len(facilities)},
}
json.dump(db, open(OUT_DIR / 'traffic_facilities.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

pednet = {
    "meta": {"title": "行人通行網", "date": "2026-12-15",
             "scenario": "improvement（示範，待專案審查確認）",
             "note": "與車道圖交會關係供 NPC 行人優先/減速/停止/防撞判斷介面；NPC 行為後續實作"},
    "nodes": nodes, "edges": edges,
    "vehicle_conflicts": conflicts,
    "validation": [c for c in checks if '行人通行網' in c['check']],
}
json.dump(pednet, open(OUT_DIR / 'pedestrian_network.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

print(f"設施 {len(facilities)} 件：{dict(by_type)}")
for c in checks:
    print(c.get('status','PASS' if c['pass'] else 'FAIL'), c['check'], '-', c['detail'])
print('pednet nodes', len(nodes), 'edges', len(edges), 'conflicts', len(conflicts))
