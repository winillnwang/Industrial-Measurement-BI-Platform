# Power BI Desktop 報表

## 開啟展示專案

用近期版本的 Windows Power BI Desktop 開啟 [MeasurementBI.pbip](powerbi/MeasurementBI.pbip)。請保留同資料夾下的 `MeasurementBI.Report` 和 `MeasurementBI.SemanticModel`。第一次開啟可在「常用」按「重新整理」，載入報表內建的 3,363 筆模擬讀值和 2 筆匯入批次。預設 `CsvFolder` 留空，直接使用內建資料，無須資料庫連線。

## 重新整理本機匯出

1. 在專案根目錄執行 `python manage.py export_bi`（或使用虛擬環境的 Python）。
2. 在 Power BI Desktop 的「常用」功能區，展開「轉換資料」並選「編輯參數」。把 `CsvFolder` 設成 `reports\bi` 的完整路徑。
3. 按「確定」，再按「重新整理」。要回到內建展示資料時，將參數清空並重新整理。

## Power BI Desktop 實測

在 Power BI Desktop 2.161.851.0 驗證兩頁報表。內建資料顯示 3,363 筆量測、3,264 筆合格、99 筆不合格，量測合格率為 97.06%。篩選 EQ-001 後顯示 673 筆。ETL 頁顯示 2 批、3,363 筆接受、1 筆拒絕及 1 筆重複。

另以專案匯出的獨立 CSV 重新整理。品質總覽更新為 120 筆量測、118 筆合格，ETL 頁更新為 1 批、120 筆接受。

## 從 PostgreSQL 建立資料連線

1. 用 PostgreSQL 部署專案，完成 migration 和 seed_demo。
2. 以資料庫擁有者執行 `views.sql`，建立兩個視圖。
3. 建立唯讀 BI 帳號（自行設定安全密碼），授予資料庫 CONNECT、public schema USAGE 與兩個 view 的 SELECT 權限。勿以資料庫超級使用者連接 Power BI。
4. Power BI Desktop → 取得資料 → PostgreSQL 資料庫 → 選擇兩個視圖；Import 模式。
5. 新增 `Calendar = CALENDAR(MIN('bi_measurement_fact'[local_date]), MAX('bi_measurement_fact'[local_date]))`，標示日期資料表並以 Calendar[Date] 1:* 連到 fact[local_date]。
6. 將 measures.dax 中每個度量值分別建立；百分比格式設定為 0.00%。

## 品質總覽頁
* 日期、產品、設備、量測項目切片器。
* KPI：Measurement Count、Pass Count、Measurement Yield、Fail Count。
* 折線圖：Calendar[Date] / Measurement Yield。
* 長條圖：device_code / Failure Rate。
* 長條圖：metric / Fail Count。
* 表格：measured_at、source_id、device_code、metric、value、lsl、usl、result。

## ETL 品質頁
* KPI：ETL Accepted、ETL Rejected、ETL Duplicates、ETL Reject Rate。
* 批次表格：id、source、started_at、accepted、duplicates、rejected。

注意：量測合格率不是整機產品良率；未蒐集設備運行時間，因此不報告稼動率。SPC 由 Python 依單一產品、設備、量測項目、規格計算，不混合不同單位。
