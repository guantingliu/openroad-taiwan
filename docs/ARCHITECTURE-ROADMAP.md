# 架構與路線圖
架構：Overpass/OSM 格式 JSON 輸入 → road_engine（中心線/橫斷面/融合/裁切/連通）
→ 通用路口參數（junction.py）→ road_markings / pedestrian_safety /
regulation_db（組件）→ export_components_r4（GeoJSON/GLB，孔洞保留、法線修正、
設施獨立 ID）→ verify_glb_r4（獨立驗證）→ preview/components 編輯檢視。
一鍵管線：src/demo_pipeline.py。人工修正 overrides 鎖定層獨立於自動生成。
現況（real）與改善方案（improvement）分開管理；推算資料標 estimated 與可信度。
路線圖：編輯即時同步 → 幹道批次擴展與跨區銜接 → 輕軌獨立圖層與路權介面
→ 政府運輸資料正式介接（授權確認後）→ 3D 渲染驗證。
v0.1.0-alpha 已以 Apache-2.0 公開於 GitHub（guantingliu/openroad-taiwan），
高雄為第一個研究驗證城市；公開範例為虛構合成道路。
