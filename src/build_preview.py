#!/usr/bin/env python3
"""把 scene.json（+設施/行人網/標線，若存在）嵌入 preview_template.html。
用法：python src/build_preview.py --scene examples/scene.json --out examples/preview.html
"""
import argparse, json, pathlib
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass
ROOT = pathlib.Path(__file__).resolve().parents[1]
def main(argv=None):
    ap = argparse.ArgumentParser(description="建立 2D 預覽/編輯器頁")
    ap.add_argument("--template", default=str(ROOT / "examples/preview_template.html"))
    ap.add_argument("--scene", default=str(ROOT / "examples/scene.json"))
    ap.add_argument("--facilities", default=None)
    ap.add_argument("--pedestrian-network", default=None)
    ap.add_argument("--markings", default=None)
    ap.add_argument("--out", default=str(ROOT / "examples/preview.html"))
    a = ap.parse_args(argv)
    scene_path = pathlib.Path(a.scene)
    tpl = pathlib.Path(a.template).read_text(encoding="utf-8")
    scene = json.loads(scene_path.read_text(encoding="utf-8"))
    defaults = {"traffic_facilities": a.facilities or scene_path.parent / "traffic_facilities.json",
                "pedestrian_network": a.pedestrian_network or scene_path.parent / "pedestrian_network.json",
                "road_markings": a.markings or scene_path.parent / "road_markings.json"}
    for key, fn in defaults.items():
        if pathlib.Path(fn).exists():
            scene[key] = json.loads(pathlib.Path(fn).read_text(encoding="utf-8"))
    assert "__SCENE__" in tpl
    pathlib.Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.out).write_text(tpl.replace("__SCENE__", json.dumps(scene, ensure_ascii=False)), encoding="utf-8")
    print("preview rebuilt:", a.out, "embedded:",
          [k for k in scene if k in defaults])
if __name__ == "__main__":
    main()
