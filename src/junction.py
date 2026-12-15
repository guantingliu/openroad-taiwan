#!/usr/bin/env python3
"""通用路口參數解析：行人安全與標線生成器共用。

不寫死任何路名或 OSM ID。路口由下列任一方式指定（優先序）：
1. --junction-config JSON（見 examples/junction.json 格式）
2. --main-road / --cross-road（路名或 OSM ID）與 --center-m x,y
3. scene.json intersections 中第一個平面路口（主路取較寬者）
寬度優先序：設定檔 > scene profile/components > 分類預設估算。
所有寬度皆為估算/示範參數，不得冒充實測。
"""
import json, math, pathlib
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parents[1]

def _norm(v):
    n = math.hypot(*v) or 1.0
    return (v[0] / n, v[1] / n)

def _sub(a, b): return (a[0] - b[0], a[1] - b[1])
def _dot(a, b): return a[0] * b[0] + a[1] * b[1]

def dir_near(centerline, p):
    i = min(range(len(centerline) - 1),
            key=lambda i: math.hypot(centerline[i][0] - p[0], centerline[i][1] - p[1]))
    return _norm(_sub(centerline[i + 1], centerline[i]))

def profile_near(road, p):
    prof = road.get("profile") or []
    if not prof:
        return (5.5, 5.5)
    cl = road["centerline"]
    i = min(range(len(cl)), key=lambda i: math.hypot(cl[i][0] - p[0], cl[i][1] - p[1]))
    pr = prof[min(i, len(prof) - 1)]
    return (float(pr.get("left_m", 5.5)), float(pr.get("right_m", 5.5)))

def find_road(scene, selector):
    if selector is None:
        return None
    for r in scene.get("roads", []):
        if str(selector) in (str(r.get("osm_id")), r.get("name")):
            return r
    raise ValueError(f"scene 中找不到道路: {selector!r}（可用路名或 OSM ID）")

def load_config(path):
    if not path:
        return {}
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))

def resolve_junction(scene, config=None, main_selector=None, cross_selector=None,
                     center_m=None):
    cfg = dict(config or {})
    main = find_road(scene, main_selector or cfg.get("main_road"))
    cross = find_road(scene, cross_selector or cfg.get("cross_road"))
    center = center_m or cfg.get("center_m")
    if main is None or cross is None or center is None:
        # 由 scene intersections 推導：平面路口、兩條不同道路
        roads = {r["osm_id"]: r for r in scene.get("roads", [])}
        for inter in scene.get("intersections", []):
            ids = [i for i in inter.get("roads", []) if i in roads]
            if len(ids) < 2 or inter.get("grade_separated"):
                continue
            cand = [roads[i] for i in ids[:2]]
            widths = [sum(profile_near(r, inter["pos"])) for r in cand]
            order = sorted(range(2), key=lambda k: -widths[k])
            main = main or cand[order[0]]
            cross = cross or cand[order[1]]
            center = center or inter["pos"]
            break
    if main is None or cross is None:
        raise ValueError("無法解析路口：請提供 --junction-config 或 --main-road/--cross-road")
    if center is None:
        # 兩中心線最近點中點
        best = min(((math.hypot(a[0]-b[0], a[1]-b[1]), a, b)
                    for a in main["centerline"] for b in cross["centerline"]))
        center = [(best[1][0] + best[2][0]) / 2, (best[1][1] + best[2][1]) / 2]
    C = (float(center[0]), float(center[1]))

    u = dir_near(main["centerline"], C)
    if u[0] < 0 or (abs(u[0]) < 1e-9 and u[1] < 0):
        u = (-u[0], -u[1])
    v_raw = dir_near(cross["centerline"], C)
    if v_raw[1] < 0 or (abs(v_raw[1]) < 1e-9 and v_raw[0] < 0):
        v_raw = (-v_raw[0], -v_raw[1])
    v = _norm((v_raw[0] - u[0] * _dot(v_raw, u), v_raw[1] - u[1] * _dot(v_raw, u)))

    ml, mr = profile_near(main, C)
    cl, cr = profile_near(cross, C)
    main_half = float(cfg.get("main_half_width_m", max(ml, mr)))
    sep = float(cfg.get("main_carriageway_separation_m", 0.0))
    main_edge = float(cfg.get("main_edge_m", sep / 2 + main_half if sep else max(ml, mr)))
    cross_left = float(cfg.get("cross_left_m", -max(cl, cr)))
    cross_right = float(cfg.get("cross_right_m", max(cl, cr)))
    median_w = float(cfg.get("main_median_width_m",
                             (main.get("components") or {}).get("median_m", 0) or 0))
    return {
        "name": cfg.get("name") or f"{main.get('name') or main['osm_id']}×{cross.get('name') or cross['osm_id']}",
        "center_m": C, "u": u, "v": v,
        "main_road": main, "cross_road": cross,
        "main_name": main.get("name") or str(main["osm_id"]),
        "cross_name": cross.get("name") or str(cross["osm_id"]),
        "main_osm_id": main["osm_id"], "cross_osm_id": cross["osm_id"],
        "main_edge_m": main_edge, "main_half_width_m": main_half,
        "main_separation_m": sep, "main_median_width_m": median_w,
        "main_sidewalk_m": float(cfg.get("main_sidewalk_m",
            (main.get("components") or {}).get("sidewalk_m", 2.0) or 2.0)),
        "cross_left_m": cross_left, "cross_right_m": cross_right,
        "cross_sidewalk_m": float(cfg.get("cross_sidewalk_m",
            (cross.get("components") or {}).get("sidewalk_m", 1.5) or 1.5)),
        "main_lanes": int(cfg.get("main_lanes", main.get("lanes") or 2)),
        "cross_lanes": int(cfg.get("cross_lanes", cross.get("lanes") or 2)),
        "crosswalk_main_offset_m": float(cfg.get("crosswalk_main_offset_m",
            max(abs(cross_left), abs(cross_right)) + 6.0)),
        "crosswalk_cross_offset_m": float(cfg.get("crosswalk_cross_offset_m",
            main_edge + 4.5)),
        "crosswalk_width_m": float(cfg.get("crosswalk_width_m", 3.0)),
        "refuge_width_m": float(cfg.get("refuge_width_m",
            min(0.9, median_w) if median_w > 0 else 0.9)),
        "extent_m": float(cfg.get("extent_m", 60.0)),
        "config": cfg,
    }

def add_junction_args(ap, scene_default=None, out_dir_default=None):
    ap.add_argument("--scene", default=str(scene_default or ROOT / "examples/scene.json"),
                    help="road_engine 輸出的 scene.json")
    ap.add_argument("--junction-config", default=None,
                    help="路口參數 JSON（格式見 examples/junction.json）")
    ap.add_argument("--main-road", default=None, help="主路路名或 OSM ID")
    ap.add_argument("--cross-road", default=None, help="橫交路路名或 OSM ID")
    ap.add_argument("--center-m", default=None, help="路口中心區域座標 x,y（公尺）")
    ap.add_argument("--out-dir", default=str(out_dir_default or ROOT / "examples"),
                    help="輸出目錄")
    return ap

def junction_from_args(args):
    scene = json.loads(pathlib.Path(args.scene).read_text(encoding="utf-8"))
    center = None
    if getattr(args, "center_m", None):
        center = [float(x) for x in args.center_m.split(",")]
    j = resolve_junction(scene, load_config(args.junction_config),
                         args.main_road, args.cross_road, center)
    return scene, j
