# OpenRoad Taiwan 測試報告 R3（2026-12-15，待獨立複核、專案擁有者最終驗收）

狀態五級：PASS / FAIL / WARNING / NOT_TESTED / BLOCKED。未驗證項目不得 PASS。
範圍：擷取 400m／施工 300m 真幾何裁切，測試路口，OSM Overpass 暫代，單位公尺。

| 項目 | 狀態 | 證據 |
|---|---|---|
| R3-1 施工300m真幾何裁切 | PASS | components_r3/ 全組件 intersection 裁切；推算停車施工區874筆、擷取區外2,304筆分開 parking_capture_only.json |
| R3-1 boundary_nodes 真交點 | PASS | 52筆解析交點，距原點誤差max 0.0m（R2 118筆非真交點已取代） |
| R3-2 GLB孔洞保留 | PASS | 裁切後路面孔洞19、人行道18（原400m路面58/人行道17，裁切後減少屬範圍外）；頂面三角化面積與形狀面積差0.0% |
| R3-3 高架高程分離 | WARNING | layer1=5.5m、layer2=11.0m 估算（低可信度非實測）；路面Y範圍[0.0, 11.2]，不再壓至0 |
| R3-3 封閉網格 | WARNING | 頂+底+側牆；非流形邊 pavement/sidewalks/medians/facilities/parking=0，markings=2（標線相切點，待獨立複核者判定） |
| R3-4 設施39件完整匯出 | PASS | 防撞柱16/坡道8/外推4/號誌4/護欄4/庇護島2/抬升穿越1=39，components_r3/facilities.* 與 GLB |
| R3-5 編輯同步實測 | WARNING | Node DOM/Canvas stub 執行 preview 腳本：繪圖呼叫48,950、編輯後車道線222→126、推算停車3,178→3,341、edits=2；非真實瀏覽器截圖（Chrome headless 被政策擋），融合面/標線待重跑引擎 |
| R3-6 路幅一致性 | WARNING | 橫交路7斷面中位數11.0m、16.5m離群並列兩口徑；色帶寬≠真實路寬，第3級估算不得作施工路寬 |
| R3-7 庇護島兩方案 | WARNING | A窄島0.9m侵入0/停等5.4m²；B加寬2.0m停等12m²須車道重分配；待專案擁有者決定 |
| GLB實際載入3D引擎渲染 | NOT_TESTED | header/面積/流形程式驗證，未在Three.js/下游 3D 整合實測 |
| preview真實瀏覽器截圖 | NOT_TESTED | Chrome headless政策擋下，僅Node stub執行 |
| TDX正式介接 | BLOCKED | 訪客401/429非成功取得；正式介接待確認 |
| 政府圖資授權 | BLOCKED | Digiroad/3D模型授權待確認 |
| 現況設施/標線現場調查 | NOT_TESTED | 現況為空待調查 |
| 通行測試8/8、分隔帶開口10處 | PASS | 沿R2 scene.json junction_report（未重跑引擎） |
