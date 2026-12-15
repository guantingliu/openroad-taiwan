# OpenRoad Taiwan 測試報告 R2（2026-12-15，待獨立複核、專案擁有者最終驗收）

狀態五級：PASS / FAIL / WARNING / NOT_TESTED / BLOCKED。未驗證項目不得 PASS。
範圍：擷取 400m／施工 300m，測試路口，OSM Overpass 暫代資料，單位公尺。

| 項目 | 狀態 | 證據 |
|---|---|---|
| 可重複生成（引擎三支重跑一致） | PASS | R1 獨立複核者獨立執行逐位元組一致；R2 重跑輸出正常 |
| 路面 union 融合+轉角 fillet 103 處 | PASS | scene.json junction_report；實際中位數 5.0m、最小 0.5m |
| 分隔帶路口開口 10 處、主路口 8.0m | PASS | junction_report.median_openings |
| 通行測試 8/8（尊重單向、路面內） | PASS | junction_report.traffic_tests |
| 右轉北→西半徑 3.0m 偏小 | WARNING | 小客車需 5.5–6m，待實測路寬複核 |
| 建築衝突 24 筆保留原輪廓 | PASS | conflicts.json，最大 122 m² |
| 擷取/施工範圍區分+跨區銜接 | PASS | meta 兩範圍、boundary_nodes 118 筆 |
| 推算停車位置標示 estimated | PASS | 3,178 筆全 estimated=true，非真實格 |
| 庇護島不侵入車道（R2 修正） | PASS | 島寬 0.9m≤0.93m，侵入 0.00m |
| 庇護島寬度偏窄（0.9m） | WARNING | 加寬需車道重分配，待專案擁有者確認 |
| 設施不阻擋必要出入口 | NOT_TESTED | 無出入口資料 |
| 停車格與車庫出入口衝突 | NOT_TESTED | 無出入口資料 |
| 正射影像比對標線 | NOT_TESTED | 介面預留，未實際比對 |
| 路幅圖磚量測（主路 23.2m/橫交路 11.0m） | WARNING | 第3級估算，圖磚為加註電子地圖樣式，誤差 ±1.1m 以上 |
| GLB 匯出 header/node 驗證 | PASS | 六 node、890,840 bytes、magic/version/length 驗證 |
| GLB 實際載入 3D 引擎渲染 | NOT_TESTED | 未在 Three.js/下游 3D 整合 環境實測 |
| preview 瀏覽器實際渲染 | NOT_TESTED | JS 語法檢查通過，未截圖驗證 |
| 編輯同步（車道線/推算停車 JS 重算） | WARNING | 程式已實作，未瀏覽器實測；融合面/標線須重跑引擎 |
| TDX 正式介接（OAuth 取資料） | BLOCKED | 訪客 401/429 非成功取得；金鑰在專案擁有者帳號，正式介接待確認 |
| 政府圖資授權（Digiroad/3D 模型） | BLOCKED | 授權/存取待確認，D 類 |
| 法規逐條條號核對 | NOT_TESTED | 241 項盤點完成，未逐條核對標待查證 |
| 現況設施/標線現場調查 | NOT_TESTED | 現況為空，待調查 |

## 路寬可信度
政府實測 0、OSM 標記 0、電子地圖/影像量測 2 條路（主路、橫交路，第3級）、
車道推算 17 段、分類預設 158 段、人工確認 0。18m/11m 皆歷史預設（獨立複核者裁決待專案擁有者確認）。

## 行人安全～33
同 R1，另 R2 修正庇護島侵入、推算停車改名、測試狀態五級。
政府圖資研究：YouBike 公開 feed 實測高雄 1,534 站；TDX 訪客 401 為未取得資料，不得視為成功。
