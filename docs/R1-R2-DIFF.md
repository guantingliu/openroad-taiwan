# OpenRoad Taiwan R1 → R2 差異對照表（2026-12-15）

獨立複核者 R1 複核：原型與可重複生成有條件通過，非專案擁有者最終驗收。R1 ZIP 保留不覆蓋，R2 為新檔。

| # | R1 差異 | R2 修正 | 證據 |
|---|---|---|---|
| 1 | 400m 範圍未區分擷取/施工 | 引擎 `--radius` 擷取 400m、`--build-radius` 施工 300m；每段標 `in_construction_range`/`clipped_at_construction_boundary`；`boundary_nodes` 118 筆跨區銜接介面（osm_node_id+road_osm_id 對接）；preview 畫兩範圍圈 | scene.json meta、boundary_nodes |
| 2 | 3,178 停車位置冒充真實格 | 全面改名「推算停車位置（非真實停車格）」，欄位 `estimated=true`+來源+可信度第4級；preview 圖層與編輯欄同步改名；GLB node `parking_estimated` | scene.json parking_points、preview.html |
| 3 | 測試未驗證標 PASS | TEST-REPORT 改 PASS/FAIL/WARNING/NOT_TESTED/BLOCKED 逐項重評；產生器 check 加 `status`，未驗證自動 NOT_TESTED | TEST-REPORT.md、traffic_facilities.json、road_markings.json validation |
| 4 | 編輯後施工資料不同步 | 編輯器 JS 即時重算車道線+推算停車位置並同步繪製；融合路面/路口圓角/標線誠實標示須匯出 overrides 依序重跑五支程式，畫面橫幅明示 | preview_template.html regenDerived() |
| 5 | 庇護島侵入車道約 0.53m | 島寬 2.0m→0.9m（≤分隔帶推算寬 0.93m），侵入 0.00m 幾何檢查 PASS；加寬備選需車道重分配待專案擁有者確認；現況（空）與改善分開保留 | pedestrian_safety.py、traffic_facilities.json |
| 6 | 無 下游 3D 整合 分組件施工幾何/GLB | `export_components.py`：components/ 六組件 GeoJSON+JSON（路面27/分隔島7/人行道155/標線168/設施15/推算停車3178）+ `scene_components.glb` 六 node、公尺、Y-up、header 驗證通過 | components/manifest.json |
| 7 | 路幅未以本機影像校正 | `measure_road_width.py` 量測：主路總寬中位數 23.2m（6 斷面 20.5–24.8m）、橫交路 11.0m（6 斷面，北段 9.9–14.3、南段 7.7）；第3級估算，方法/位置/誤差來源全記錄。揭露：正射 MBTiles 圖磚實為加註電子地圖樣式，非純正射 | road_width_measurement.json |
| 8 | 政府授權/TDX 待確認 | 文件明標：訪客 401/429 非成功取得資料；TDX 正式介接與政府圖資授權維持待確認；金鑰不入 ZIP/HTML/GLB（掃描驗證） | TEST-REPORT.md、GAP-LIST.md、add33-gov-data/ |

## 路幅量測對照
- 主路：量測總寬 23.2m vs 歷史預設 18m（雙向）偏低、引擎 11m×2+0.93≈22.9m 接近量測（差 0.3m 在誤差內）。
- 橫交路：量測 11.0m vs 示範鎖定 8.0m（4.5+3.5，待確認）明顯偏低，建議後續以量測值重估橫斷面，待專案擁有者確認後才改鎖定。
- 誤差：圖磚 1.10 m/px、色帶符號寬≠實際路面邊緣、標籤遮擋、人行道是否含入未知。非政府實測，不得冒充第1級。
