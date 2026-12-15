# OpenRoad Taiwan R2 → R3 差異對照表（2026-12-15）

獨立複核者 R2 複核：部分修正接受、施工幾何未通過。R1/R2 ZIP 保留不覆蓋，R3 新檔。專案擁有者核准進行 R3。

| # | R2 問題 | R3 修正 | 證據 |
|---|---|---|---|
| 1 | 施工範圍未真裁切，停車2,304/3,178在300m外，boundary 118非真交點 | export_components_r3.py 全組件300m intersection裁切；停車施工874/擷取外2,304分檔；boundary真交點52筆誤差0m | components_r3/manifest.json、boundary_nodes.json |
| 2 | GLB遺失孔洞（路面58/人行道17） | earcut孔洞三角化；裁切後路面19/人行道18孔保留，面積差0.0% | manifest glb_verify |
| 3 | 高架高程壓至0-0.02m、非封閉網格 | layer高程估算-5.5/0/5.5/11.0m（低可信度標示）；頂+底+側牆封閉，非流形邊多數0、markings 2 | scene_components_r3.glb |
| 4 | 設施39僅匯出15 | 39全數（point圓盤/polyline緩衝/polygon），數量對照manifest | facilities.geojson |
| 5 | 編輯同步未實測 | Node stub實執行preview+模擬編輯，繪圖48,950呼叫、同步重算驗證；真瀏覽器截圖NOT_TESTED誠實標示 | preview_headless_test.js |
| 6 | 路幅報告/JSON不一致 | 橫交路7斷面為準、16.5m離群兩口徑並列、色帶≠路寬降級WARNING | road_width_measurement_r3.json |
| 7 | 庇護島偏窄未定案 | A原方案+B加寬替代並存比較，待專案擁有者決定 | refuge_alternatives.json |
| 8 | 驗收證據 | TEST-REPORT-R3五級、manifest驗證數字、本對照表、R3 ZIP+SHA256+密鑰掃描 | TEST-REPORT-R3.md |

未擴展全市、未部署、不付費、原始資產未覆蓋。最終驗收由專案擁有者決定。
