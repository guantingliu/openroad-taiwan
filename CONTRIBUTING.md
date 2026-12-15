# 貢獻指南
- 先開 issue 說明問題/提案，附重現步驟與資料來源可信度。
- 程式以 Python 3.11+，幾何運算優先用 shapely 批次處理，不手繪逐條道路。
- 路口相關生成一律走通用參數（src/junction.py、examples/junction.json），
  不得寫死路名、OSM ID 或固定設施件數。
- 不得提交私人資料、API 金鑰、未授權圖資；真實 OSM 資料須附 ODbL 標示，
  公開範例優先使用虛構合成道路。
- 測試：`python -m pytest tests/`（Linux/macOS/Windows 皆可）；
  新功能附回歸測試，狀態用 PASS/FAIL/WARNING/NOT_TESTED/BLOCKED，
  未驗證不得標 PASS。CI 見 .github/workflows/ci.yml。
- 推算資料必須標 estimated 與可信度，不得冒充實測；現況與改善方案分開。
- 貢獻內容視為以 Apache License 2.0 授權（見 LICENSE）。
