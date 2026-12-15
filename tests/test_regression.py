"""回歸測試：孔洞保留、施工裁切、法線/winding、設施生成、GLB 驗證、
通用路口參數（不寫死路名/OSM ID）、一鍵合成示範管線。"""
import json, pathlib, subprocess, sys
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

# 必要相依：缺少時必須讓測試收集失敗（CI 紅燈），不得 skip 誤判通過。
import mapbox_earcut  # noqa: F401
import numpy  # noqa: F401
import shapely  # noqa: F401
from shapely.geometry import Polygon, box  # noqa: E402
import export_components_r4 as ex  # noqa: E402
from junction import resolve_junction  # noqa: E402


def test_hole_preserved_triangulation():
    poly = Polygon([(0, 0), (20, 0), (20, 20), (0, 20)],
                   holes=[[(5, 5), (15, 5), (15, 15), (5, 15)]])
    pos, nor, idx, ver = ex.build_mesh([(poly, 0.0, 0.2, {})], union=False)
    assert ver["holes_preserved"] == 1
    assert ver["area_diff_pct"] < 0.01
    assert ver["nonmanifold_edges"] == 0
    assert ver["winding_inconsistent_directed_edges"] == 0


def test_top_normals_up_bottom_down():
    poly = Polygon([(0, 0), (20, 0), (20, 20), (0, 20)],
                   holes=[[(5, 5), (15, 5), (15, 15), (5, 15)]])
    _, _, _, ver = ex.build_mesh([(poly, 0.0, 0.2, {})], union=False)
    up, total = (int(x) for x in ver["top_faces_normal_up"].split("/"))
    down, btotal = (int(x) for x in ver["bottom_faces_normal_down"].split("/"))
    assert up == total > 0 and down == btotal > 0
    assert ver["signed_volume_m3"] > 0


def test_construction_clipping():
    big = box(-400, -10, 400, 10)
    parts = ex.clip(big, radius=300)
    assert parts
    for p in parts:
        for x, y in p.exterior.coords:
            assert (x * x + y * y) ** 0.5 <= 300.01
    assert sum(p.area for p in parts) < big.area
    # 完全在範圍外者裁切後為空
    assert ex.clip(box(400, 400, 500, 500), radius=300) == []


def test_boundary_nodes_true_intersections():
    scene = {"roads": [{"osm_id": 1, "name": "合成路", "layer": 0, "oneway": False,
                        "centerline": [[-400, 0], [400, 0]]}]}
    bn = ex.boundary_nodes(scene, radius=300)
    assert len(bn) == 2
    for n in bn:
        assert abs((n["pos_m"][0] ** 2 + n["pos_m"][1] ** 2) ** 0.5 - 300) < 0.01


def _synthetic_scene(main="甲路", cross="乙路", main_id=9001, cross_id=9002):
    def road(rid, name, cl, lanes, half):
        return {"osm_id": rid, "name": name, "centerline": cl, "lanes": lanes,
                "profile": [{"left_m": half, "right_m": half} for _ in cl],
                "components": {"sidewalk_m": 2.0, "median_m": 1.5}}
    return {"meta": {"center": [23.5, 121.0]},
            "roads": [road(main_id, main, [[-100, 0], [0, 0], [100, 0]], 4, 7.5),
                      road(cross_id, cross, [[0, -100], [0, 0], [0, 100]], 2, 4.0)],
            "intersections": [{"pos": [0, 0], "roads": [main_id, cross_id],
                               "grade_separated": False}],
            "median_bands": [], "pavement_surfaces": [], "sidewalk_surfaces": [],
            "footway_surfaces": [], "parking_points": []}


def test_junction_generic_names_and_ids():
    scene = _synthetic_scene()
    j = resolve_junction(scene, {"main_road": "甲路", "cross_road": "乙路",
                                 "center_m": [0, 0]})
    assert j["main_name"] == "甲路" and j["cross_osm_id"] == 9002
    assert j["main_edge_m"] == 7.5 and j["cross_right_m"] == 4.0
    # 以 OSM ID 指定亦可；未指定時由 intersections 推導（較寬者為主路）
    j2 = resolve_junction(scene, {}, main_selector="9002", cross_selector="9001",
                          center_m=[0, 0])
    assert j2["main_name"] == "乙路"
    j3 = resolve_junction(scene)
    assert j3["main_name"] == "甲路"


def test_no_hardcoded_site_names_in_src():
    bad = ["\u4e5d\u5982", "\u5149\u6b66", "243803575", "1013857467", "207462273"]  # 原測試站點路名/ID，不得寫死
    for p in (ROOT / "src").glob("*.py"):
        t = p.read_text(encoding="utf-8")
        assert not any(b in t for b in bad), p


@pytest.fixture(scope="module")
def demo_out(tmp_path_factory):
    out = tmp_path_factory.mktemp("demo")
    subprocess.run([sys.executable, str(ROOT / "src/demo_pipeline.py"),
                    "--out-dir", str(out)], check=True,
                   capture_output=True, text=True, encoding='utf-8')
    return out


def test_demo_pipeline_end_to_end(demo_out):
    scene = json.loads((demo_out / "scene.json").read_text(encoding='utf-8'))
    assert len(scene["roads"]) == 2 and len(scene["intersections"]) == 1
    assert scene["demo_paths"], "通用通行示範路徑應由路口推導生成"
    marks = json.loads((demo_out / "road_markings.json").read_text(encoding='utf-8'))
    fac = json.loads((demo_out / "traffic_facilities.json").read_text(encoding='utf-8'))
    assert len(marks["markings"]) > 50
    assert len(fac["facilities"]) > 0
    assert all(f["scenario"] == "improvement" for f in fac["facilities"])
    assert (demo_out / "preview.html").exists()
    assert (demo_out / "components.html").exists()
    manifest = json.loads((demo_out / "components/manifest.json").read_text(encoding='utf-8'))
    assert manifest["stats"]["facilities_total"] == len(fac["facilities"])
    assert manifest["glb_verify"]["markings"]["nonmanifold_edges"] == 0
    assert manifest["glb_verify"]["facilities"]["independent_nodes"] == len(fac["facilities"])


def test_verify_glb_expected_count_from_input(demo_out):
    glb = demo_out / "components/scene_components.glb"
    fac = json.loads((demo_out / "traffic_facilities.json").read_text(encoding='utf-8'))
    n = len(fac["facilities"])
    ok = subprocess.run([sys.executable, str(ROOT / "src/verify_glb_r4.py"),
                         str(glb), "--expected-facilities", str(n)],
                        capture_output=True, text=True, encoding='utf-8')
    assert ok.returncode == 0 and "VERIFY PASS" in ok.stdout
    # 件數依輸入：給錯件數必須失敗（非固定 39）
    bad = subprocess.run([sys.executable, str(ROOT / "src/verify_glb_r4.py"),
                          str(glb), "--expected-facilities", str(n + 1)],
                         capture_output=True, text=True, encoding='utf-8')
    assert bad.returncode != 0
    # 以 facilities JSON 指定件數亦可
    ok2 = subprocess.run([sys.executable, str(ROOT / "src/verify_glb_r4.py"),
                          str(glb), "--facilities-json",
                          str(demo_out / "traffic_facilities.json")],
                         capture_output=True, text=True, encoding='utf-8')
    assert ok2.returncode == 0


def test_facility_generation_other_junction(demo_out, tmp_path):
    """換一組虛構路名/寬度，設施與標線仍可生成（通用參數證明）。"""
    cfg = {"name": "甲路×乙路", "main_road": "示範東西路",
           "cross_road": "示範南北路", "center_m": [0, 0],
           "main_half_width_m": 9.0, "main_median_width_m": 2.0,
           "cross_left_m": -5.0, "cross_right_m": 5.0,
           "refuge_width_m": 1.2}
    cfg_path = tmp_path / "junction2.json"
    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False), encoding='utf-8')
    for script, outfile in [("pedestrian_safety.py", "traffic_facilities.json"),
                            ("road_markings.py", "road_markings.json")]:
        subprocess.run([sys.executable, str(ROOT / "src" / script),
                        "--scene", str(demo_out / "scene.json"),
                        "--junction-config", str(cfg_path),
                        "--out-dir", str(tmp_path)], check=True,
                       capture_output=True, text=True, encoding='utf-8')
        data = json.loads((tmp_path / outfile).read_text(encoding='utf-8'))
        key = "facilities" if "facilities" in data else "markings"
        assert len(data[key]) > 0
