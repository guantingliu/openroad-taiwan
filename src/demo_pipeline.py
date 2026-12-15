#!/usr/bin/env python3
"""一鍵完整合成示範：道路 → 標線 → 行人安全設施 → GLB → 預覽/組件頁。

全部使用虛構合成道路（examples/demo-overpass.json + junction.json），
無真實圖資、無 API 金鑰。輸出至 --out-dir（預設 examples/）。
用法：python src/demo_pipeline.py [--out-dir examples]
"""
import argparse, json, pathlib, subprocess, sys
import sys as _sys  # Windows cp1252/cp950 console: force UTF-8 output
try:
    _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    _sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"

def run(step, cmd):
    print(f"\n== {step} ==\n$ {' '.join(str(c) for c in cmd)}", flush=True)
    subprocess.run([str(c) for c in cmd], check=True)

def main(argv=None):
    ap = argparse.ArgumentParser(description="一鍵合成示範管線")
    ap.add_argument("--out-dir", default=str(ROOT / "examples"))
    ap.add_argument("--input", default=str(ROOT / "examples/demo-overpass.json"))
    ap.add_argument("--junction-config", default=str(ROOT / "examples/junction.json"))
    ap.add_argument("--center", default="23.5000,121.0000",
                    help="合成示範座標原點 lat,lon（虛構路口）")
    a = ap.parse_args(argv)
    out = pathlib.Path(a.out_dir); out.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    scene = out / "scene.json"
    run("1 道路生成", [py, SRC / "road_engine.py", "--input", a.input,
        "--center", a.center, "--overrides", ROOT / "examples/overrides.json",
        "--out", scene,
        "--source-label", "虛構合成示範資料（自製，無真實圖資）",
        "--license-label", "合成資料，Apache License 2.0（見 LICENSE）"])
    run("2 標線生成", [py, SRC / "road_markings.py", "--scene", scene,
        "--junction-config", a.junction_config, "--out-dir", out])
    run("3 行人安全設施", [py, SRC / "pedestrian_safety.py", "--scene", scene,
        "--junction-config", a.junction_config, "--out-dir", out])
    comp = out / "components"
    run("4 GLB 匯出", [py, SRC / "export_components_r4.py", "--scene", scene,
        "--markings", out / "road_markings.json",
        "--facilities", out / "traffic_facilities.json", "--out-dir", comp])
    fac = json.loads((out / "traffic_facilities.json").read_text(encoding="utf-8"))
    run("5 GLB 獨立驗證（件數依輸入）", [py, SRC / "verify_glb_r4.py",
        comp / "scene_components.glb",
        "--expected-facilities", str(len(fac.get("facilities", [])))])
    run("6 2D 預覽/編輯器", [py, SRC / "build_preview.py", "--scene", scene,
        "--out", out / "preview.html"])
    run("7 組件總覽", [py, SRC / "build_components.py",
        "--out", out / "components.html"])
    marks = json.loads((out / "road_markings.json").read_text(encoding="utf-8"))
    manifest = json.loads((comp / "manifest.json").read_text(encoding="utf-8"))
    summary = {
        "scene": str(scene), "markings": len(marks.get("markings", [])),
        "facilities": len(fac.get("facilities", [])),
        "glb": str(comp / "scene_components.glb"),
        "glb_bytes": manifest["glb_bytes"], "glb_nodes": len(manifest["glb_nodes"]),
        "preview": str(out / "preview.html"),
        "components_page": str(out / "components.html"),
    }
    print("\nDEMO PIPELINE PASS", json.dumps(summary, ensure_ascii=False))
    return summary

if __name__ == "__main__":
    main()
