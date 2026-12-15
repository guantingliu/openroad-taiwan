# OpenRoad Taiwan v0.1.0-alpha

> **⚠️ 研究原型聲明：本專案是研究原型，尚非正式道路工程施工工具。**
> 產出的幾何、路寬、標線與設施位置多為推算或預設值，未經實測核實，
> **不得作為道路工程設計、施工、安全評估或法規遵循的依據**。
> 正式工程請委託合格專業人員並依主管機關核定圖說辦理。

**把道路中心線自動變成可編輯的 2D 施工圖幾何與 3D 模型**：台灣道路
2D 幾何生成、平面編輯、交通標線與行人安全設施參數化、3D 施工幾何
（GLB）匯出的研究原型。以高雄為第一個研究驗證城市，目標是讓城市
數位孿生、交通模擬與遊戲世界能用真實比例、可重複生成的道路網，
而不是一次性手繪模型。開源授權：Apache License 2.0（見 LICENSE）；
GitHub：https://github.com/guantingliu/openroad-taiwan

![合成示範路口](docs/demo-junction.svg)

上圖為一鍵示範生成的虛構路口示意（無真實圖資）：雙向道路、中央
分隔島、斑馬線、停止線、庇護島、防撞柱與人行道皆由參數生成。
互動版 2D 編輯器見 `examples/preview.html`，組件總覽見
`examples/components.html`（瀏覽器直接開啟）。

## 能力一覽
- **2D 生成**：中心線→融合路面、路口圓角、分隔島路口開口、施工範圍真幾何裁切、邊界真交點
- **台灣標線/設施參數化**：依《道路交通標誌標線號誌設置規則》盤點的組件庫，槽化線、紅黃線、停車格、斑馬線/停止線/待轉區協調生成；防撞柱、庇護島、人行道外推、無障礙坡道等行人安全設施獨立 ID
- **3D 匯出**：分組件 GLB（孔洞保留、法線/winding 正確、封閉網格、標線/停車/設施跟隨表面高程）＋ GeoJSON/JSON，附獨立驗證程式
- **可信度與誠實標示**：路寬/高程分級標示來源，推算資料標 estimated，現況與改善方案分開，人工修正鎖定不被重生成覆蓋

## 功能細節
- OSM Overpass 格式輸入，道路中心線→路面融合、路口圓角、分隔島開口、施工範圍真幾何裁切
- 左右寬度獨立、資料可信度分級、人工修正鎖定（overrides）
- 通用路口參數（`examples/junction.json` 或 `--main-road/--cross-road`）：標線與行人安全設施生成不寫死路名/OSM ID
- 台灣標線組件庫與法規盤點資料（引用設置規則，見 THIRD_PARTY.md）
- 分組件 GeoJSON/JSON 與 GLB 匯出（法線/winding 修正、孔洞保留、標線/停車/設施跟隨表面高程、設施獨立 ID）；`verify_glb_r4.py` 獨立驗證，設施件數依輸入
- 2D 編輯器與組件總覽（examples/preview.html、components.html，虛構合成路口）

## 安裝
需要 Python 3.11+。
```bash
# Linux / macOS
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
```
```powershell
# Windows PowerShell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 一鍵完整合成示範
道路 → 標線 → 行人安全設施 → GLB → 獨立驗證 → 預覽/組件頁，全部虛構合成道路：
```bash
python src/demo_pipeline.py --out-dir examples
```
產出：`examples/scene.json`、`road_markings.json/.geojson`、
`traffic_facilities.json`、`pedestrian_network.json`、
`components/scene_components.glb` 與組件 GeoJSON/JSON、
`preview.html`、`components.html`。

## 個別步驟
```bash
python src/road_engine.py --input examples/demo-overpass.json --center 23.5000,121.0000 --out examples/scene.json
python src/road_markings.py --scene examples/scene.json --junction-config examples/junction.json --out-dir examples
python src/pedestrian_safety.py --scene examples/scene.json --junction-config examples/junction.json --out-dir examples
python src/export_components_r4.py --scene examples/scene.json --markings examples/road_markings.json --facilities examples/traffic_facilities.json --out-dir examples/components
python src/verify_glb_r4.py examples/components/scene_components.glb --facilities-json examples/traffic_facilities.json
python src/build_preview.py --scene examples/scene.json --out examples/preview.html
python src/build_components.py --db data/regulation_db.json --out examples/components.html
python src/regulation_db.py --out-dir data   # 重新生成法規/標線資料庫
```

## 測試
```bash
pip install pytest
python -m pytest tests/ -q
```
涵蓋孔洞保留、施工裁切、法線/winding、設施生成、GLB 回歸與一鍵管線。
GitHub Actions（`.github/workflows/ci.yml`，免費額度）於 Ubuntu/Windows 跑同一套測試與示範管線。

## 資料與授權
公開展示範例為自製虛構合成道路，無真實圖資。使用者自行輸入真實
OpenStreetMap 資料時須遵守 ODbL 標示（© OpenStreetMap contributors）。
第三方清單見 THIRD_PARTY.md；排除資產見 EXCLUSIONS.md。
本專案自有程式碼與合成示範資料採 Apache License 2.0 授權，
著作權人 guantingliu（2026），全文見 LICENSE。第三方程式與資料
維持各自授權，不受本專案授權取代。

## 狀態與限制
v0.1.0-alpha 原型，已公開發布。開發經 R1–R4 四輪獨立複核
（docs/TEST-REPORT*.md、R*-DIFF.md、KNOWN_ISSUES.md），核心 3D 幾何
匯出通過複核。路寬多為推算/預設低可信度，不得作施工依據；
未驗證項目不標 PASS。架構與路線圖見 docs/ARCHITECTURE-ROADMAP.md；
貢獻方式見 CONTRIBUTING.md。
