# OpenRoad Taiwan 測試報告 R4（2026-12-15，待獨立複核、專案擁有者最終驗收）

狀態五級：PASS / FAIL / WARNING / NOT_TESTED / BLOCKED。未驗證項目不得 PASS。
範圍：R3 獨立複核指令八項修正；不重做已通過的 300m 裁切與孔洞演算法；未擴展全市、未部署、不付費、未覆蓋 R1–R3 與原始資產。
程式：export_components_r4.py（輸出 components_r4/）、verify_glb_r4.py（獨立解析 GLB 驗證）、make_viewer_r4.py。

| 項目 | 狀態 | 證據 |
|---|---|---|
| R4-1 法線/winding 修正 | PASS | 頂/底面三角依 xy signed area 正規化、平面法線、座標先量化 float32 再算 法線。六組頂面法線朝上 pavement 898/898、sidewalks 781/781、medians 243/243、markings 2528/2528、parking 1799/1799；底面朝下同數全過；winding 不一致有向邊六組皆 0；signed volume 皆正 |
| R4-1 獨立 GLB 驗證 | PASS | verify_glb_r4.py 直接解析 GLB：44 nodes、35,172 三角面、normal_mismatch 六組皆 0、非流形邊 0、winding_bad 0，VERIFY PASS |
| R4-2 標線跟隨表面高程 | PASS | 207 件 base_elevation：路面頂 0.20m×129、人行道頂 0.12m×78，layer 皆 0（本區標線均在平面路口）；不再埋入路面（R3 為 0m） |
| R4-2 停車跟隨表面高程 | WARNING | 874 件：0.20m×851、0.12m×8、5.70m（layer1 高架面）×15。15 件僅被高架路面覆蓋而跟隨高架，是否應屬平面道路待現場/獨立複核者判定，標 WARNING 不擅自改 |
| R4-2 設施跟隨表面高程 | PASS | 39 件：人行道頂 0.12m×29、路面頂 0.20m×10；GLB Y 範圍 0.12–3.12m |
| R4-3 標線非流形邊 | PASS | R3 markings 非流形 2 → R4 0（座標吸附 0.1mm＋微膨脹收縮消除相切點）；人行道孔洞頂點 T 接亦修正（收縮膨脹 2cm＋吸附 1mm），六組非流形邊全 0 |
| R4-4 設施獨立 ID | PASS | GLB 39 個獨立 node（facilities:FAC-IMP-001…039），extras 含 id/type/scenario/height_m/layer/base_elevation_m/position_m/dimensions/params；GeoJSON/JSON 同步保留 |
| R4-5 邊界誤差實際值 | PASS | boundary_nodes 52 筆真交點，pos_m 四捨五入至 mm 後距原點與 300m 最大誤差 0.000667m（約 0.67mm），manifest 記錄實際值（R3 報告 0.0m 為未計四捨五入） |
| R4-6 現況/改善與高程分類 | PASS | scenario 欄位保留（標線/設施 improvement，現況 real 待調查為空）；高程估算 -5.5/0/5.5/11.0m 低可信度標示於 props、GLB extras、檢視頁 |
| R4-7 輕軌 輕軌介面 | PASS | 僅登錄介面（add34-lrt/），本包未生成輕軌幾何；GLB extras 註明路權不得生成為一般道路或停車格 |
| R4-8 最小 3D 渲染驗證頁 | WARNING | viewer3d_r4.html 內嵌 GLB（離線 WebGL、背面剔除開啟、圖例標籤與組件開關、拖曳旋轉縮放），JS 語法檢查通過；未實際瀏覽器截圖渲染（NOT_TESTED 部分），待專案擁有者點開目視 |
| GLB 實際載入 下游 3D 整合 引擎 | NOT_TESTED | 未在 Three.js 實測 |
| preview 真實瀏覽器截圖 | NOT_TESTED | 沿 R3，僅 Node stub |
| 編輯器連動 | WARNING | 沿 R3：車道線/推算停車即時重算，融合面/標線須匯出 overrides 重跑引擎 |
| 路幅資料一致性 | WARNING | 沿 R3：第 3 級估算，色帶寬≠真實路寬，不得作施工路寬 |
| 庇護島替代方案 | WARNING | A 0.9m／B 2.0m 兩案並存，待專案擁有者決定 |
| TDX 正式介接 | BLOCKED | 正式呼叫與授權待確認 |
| 政府圖資授權 | BLOCKED | Digiroad/3D 模型授權待確認 |
| 現況設施/標線現場調查 | NOT_TESTED | 現況為空待調查 |

GLB：components_r4/scene_components_r4.glb，3,018,716 bytes，44 nodes（5 組件＋39 設施），35,172 三角面，含 NORMAL 與材質色。
