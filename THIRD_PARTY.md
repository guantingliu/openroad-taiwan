# 第三方程式、圖資及授權清單
| 項目 | 用途 | 授權 | 備註 |
|---|---|---|---|
| Shapely | 幾何運算 | BSD-3-Clause | pip 相依（requirements.txt） |
| mapbox-earcut (Python) | 孔洞三角化 | ISC | pip 相依 |
| NumPy | GLB 匯出 | BSD-3-Clause | pip 相依 |
| pytest | 測試（開發相依） | MIT | CI 安裝，不隨產品散布 |
| 合成示範資料（examples/demo-overpass.json、junction.json 及由其生成之 scene/標線/設施/預覽） | 公開展示 | 自製虛構資料，Apache License 2.0（Copyright 2026 guantingliu，見 LICENSE） | 無真實圖資、無真實路名座標 |
| OpenStreetMap 資料（僅使用者自行輸入時） | 道路/建築輸入格式 | ODbL 1.0 | © OpenStreetMap contributors，衍生資料庫 share-alike；本包未內嵌真實 OSM 幾何 |
| 台灣《道路交通標誌標線號誌設置規則》 | 標線/標誌/號誌定義引用 | 法規條文（政府法規） | 僅引用名稱/尺寸/條號，未複製官方圖例 |
| 市區道路及附屬工程設計標準 | 人行道/無障礙參數 | 法規/標準引用 | 同上 |
未包含：政府電子地圖/正射影像、運輸資料平台（TDX）資料、未授權圖資（見 EXCLUSIONS.md）。

本專案自有程式碼採 Apache License 2.0（Copyright 2026 guantingliu，全文見 LICENSE）；上列第三方項目維持各自授權，Apache-2.0 不取代 ODbL 等第三方義務。
