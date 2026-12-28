# Industrial Measurement & BI Platform

工業量測資料分析與商業智慧平台｜Python 後端、資料工程與工業品質分析求職作品

## 目標與範圍

模擬研發／測試部門的量測資料處理流程：來源 → 量測資料驗證 → 資料庫 → 統計分析 → Dashboard、API 與報表。資料皆為模擬，無真實企業或設備機密資料。

## 系統架構

```mermaid
flowchart LR
  A[Python 模擬器] --> C[ETL 資料驗證]
  B[CSV / Excel / HTTPS JSON] --> C
  C --> D[(PostgreSQL / SQLite demo)]
  C --> E[拒絕資料與批次紀錄]
  D --> F[Django / DRF]
  D --> G[Pandas / NumPy / SciPy]
  F --> H[Web dashboard / CSV]
  G --> I[Excel / 統計分析]
  D --> J[Power BI SQL views / DAX]
```

## Windows CMD 快速啟動

使用 Python 3.15，在專案資料夾執行：

```bat
setup.cmd
start_demo.cmd
```

開啟 <http://127.0.0.1:8000/>。本機預設使用 SQLite。啟動腳本會執行 migration，並在量測表為空時建立展示資料。首次設定須能從 PyPI 安裝套件。若已備妥 Python 環境，可指定其路徑：

```bat
set "PROJECT_PYTHON=C:\path\to\venv\Scripts\python.exe"
start_demo.cmd
```

只有 Django 和 DRF 的環境仍可使用核心 SQLite 功能。使用 `PROJECT_PYTHON` 時，可用該 Python 路徑替代以下 `.venv\Scripts\python.exe`。若要隔離展示資料庫，可在首次啟動前設定 `SQLITE_PATH` 為另一個檔案路徑。

```bat
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo --days 14 --samples 12
.venv\Scripts\python.exe manage.py createsuperuser
.venv\Scripts\python.exe manage.py import_measurements data\sample_measurements.csv
.venv\Scripts\python.exe manage.py export_report --period weekly
.venv\Scripts\python.exe -m pytest -q
```

管理介面使用 `/admin/`，API 需登入 Django 使用者。乾淨資料庫預設產生 5 台設備、4 種指標、14 天與每台設備每天 12 組讀值，共 3,360 筆。以不同日期範圍或樣本數重播時，重疊讀值計為重複，既有讀值保留。

### 展示流程

1. 開啟網頁品質總覽，檢視量測合格率、每日趨勢、設備不合格率及匯入紀錄。
2. 選擇產品 `P-001`、設備 `EQ-001` 和項目 `voltage`，查看同一族群的 SPC 圖。點選「匯出 CSV」可取得目前篩選結果。
3. 匯入 `data\sample_measurements.csv`，再查看批次紀錄。乾淨展示資料首次匯入會記錄 3 筆接受、1 筆重複、1 筆拒絕。
4. 開啟 [Power BI 專案](bi/powerbi/MeasurementBI.pbip)，檢視品質總覽及 ETL 匯入品質頁。

## 正式技術棧：PostgreSQL

以 PostgreSQL 管理者建立專用帳號與資料庫（密碼自行設定，不提交 Git）。CMD 環境變數如下：

```bat
set DB_ENGINE=postgresql
set DB_NAME=measurement_bi
set DB_USER=measurement
set DB_PASSWORD=YOUR_LOCAL_PASSWORD
set DB_HOST=127.0.0.1
set DB_PORT=5432
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py seed_demo
```

另可透過 Docker Compose 啟動本機展示：設定 `DB_PASSWORD` 後執行 `docker compose up --build`。Compose 的 Django runserver 和 DEBUG 僅供開發，不可直接公開到網際網路。正式部署需要 production WSGI server、TLS、權限細分、備份及管理靜態檔設定。

## 資料模型

| 實體 | 用途 |
|---|---|
| Device | 設備與啟用狀態 |
| Product | 產品主檔 |
| Specification | 每產品、量測指標的單位及規格上下限 |
| Measurement | 來源唯一 ID、設備、產品、時間、批號、讀值、規格快照、合格判定 |
| ImportBatch | ETL 成功、重複、拒絕數量統計 |
| RejectedRow | 拒絕原因及原始資料 |

### 業務規則

- 缺少欄位、未知設備或產品、錯誤單位、非有限數值、錯誤時間、超過四位小數均拒絕。
- 相同 source_id 與內容為重複；相同 ID 但內容不同為衝突，不覆寫既有紀錄。
- 每批在資料庫交易內執行；檔案結構或系統層錯誤整批回滾。
- 量測超規不代表資料無效；保留讀值，標記 FAIL。
- 規格快照保留當時判定依據；分析不混合不同單位或規格版本。
- 量測合格率 = PASS 讀值 / 所有讀值，並非整機產品良率。
- 未收集運轉/停機時間，故不虛構設備稼動率。

## 分析和自動化

```bat
.venv\Scripts\python.exe manage.py analyze_measurements --metric voltage
.venv\Scripts\python.exe manage.py export_report --period monthly --excel
.venv\Scripts\python.exe manage.py visa_demo
```

分析指令以 Pandas 分組、NumPy 計算統計量、SciPy 初步檢查常態性。SPC 以 I-MR 移動全距估計組內變異並報告 Cp/Cpk，樣本不足、製程不穩定或不符合分布假設時不應作為正式製程能力結論。Dashboard 支援單設備、產品、項目的 SPC 預覽。

`daily_report.cmd` 可在 Windows 工作排程器設定每日執行（自行選擇時間，未自動建立系統排程）。`export_report` 支援日報、截至指定日的近七日週報及月初至指定日月報。

外部 JSON API 匯入：`manage.py import_api https://your-authorized-host.example/measurements`，支援陣列或 `results` 陣列，需對應 CSV 欄位。只使用獲授權的 API；選用 Bearer Token 透過 `MEASUREMENT_API_TOKEN` 環境變數。實際廠務 API 尚未提供。

PyVISA 使用本機 YAML 模擬設備、只查詢識別及電壓，不連接實體儀器；設備整合需依真實儀器型號、協定、廠商手冊及現場安全程序另外實作。

## REST API

在 `/admin/` 登入後可瀏覽 DRF API。API 皆為唯讀、需認證，清單每頁 50 筆。

| GET | 說明 |
|---|---|
| `/api/devices/` | 設備清單 |
| `/api/measurements/?device=EQ-001&metric=voltage` | 量測清單 |
| `/api/summary/?start=2026-12-15&end=2026-12-28` | 品質總覽 |
| `/api/spc/?device=EQ-001&product=P-001&metric=voltage` | 單族群 SPC |
| `/api/batches/` | ETL 批次紀錄 |

量測清單、summary、SPC 共用 product/device/metric/start/end 篩選。日期為台灣時區、包含起訖日期。不合法日期或混合 SPC 群組回傳 400。

## Power BI

報表交付採 [Power BI Project（PBIP）](bi/powerbi/MeasurementBI.pbip)，包含兩頁報表、語意模型、DAX 及內建模擬資料。執行 `python manage.py export_bi` 可匯出最新資料，供報表以本機 CSV 重新整理。資料來源設定及 PostgreSQL 視圖詳見 [Power BI 操作說明](bi/README.md)。

## 驗收與限制

自動測試涵蓋模擬資料重播、CSV／Excel／HTTPS JSON 匯入、交易回滾、摘要與 SPC、登入後的 API、Dashboard、報表、科學統計與 PyVISA 模擬。CI 設定會分別執行 SQLite 和 PostgreSQL 測試，並建立和查詢 BI 視圖。

本專案以本機展示為交付範圍。HTTPS 匯入測試使用模擬回應，設備讀值使用 PyVISA-sim。Power BI 兩頁報表已在 Power BI Desktop 實測圖表、設備篩選，以及內建資料和匯出 CSV 的重新整理。實測數字見 [Power BI 操作說明](bi/README.md)。
