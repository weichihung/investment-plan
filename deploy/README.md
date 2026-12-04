# 個人投資規劃系統

依 `投資試算表_2026-2048.xlsx` 重建的桌機與行動版投資規劃網站。兩個入口共用 `shared/core.js` 計算核心與同一份瀏覽器設定。

- 桌機版：`web/index.html`
- 手機版：`mobile/index.html`
- GitHub Pages 桌機版：https://weichihung.github.io/investment-plan/
- GitHub Pages 手機版：https://weichihung.github.io/investment-plan/mobile.html

## 功能分頁

1. 逐年總表
2. 財務自由檢視
3. 設定
4. 持股現況
5. 投資計畫
6. 價格與配息
7. 持股推估
8. 月配息

## 主要規則

- 預設試算期間為 2026 年 43 歲至 2048 年 65 歲。
- 2026 年依目前月份自動滾動計入月份；完整年度薪資按 14 個月計，65 歲當年停止薪資。
- 預設採附檔逐年手動投資計畫，也可切換為 2028 年起的現金目標自動配置。
- 購車預設為 2030 年、總價 2,000,000 元、頭期款 50%、零利率及 40 期。
- 購車頭期款由購車前一年度銀行期末餘額支付，不出售 00919 或其他股票；現金不足時顯示警示。
- 銀行存款年底下限為 650,000 元。
- 股利以年初持股與當年度每股配息估算，最新配息資料先折減 20%；當年度新買進部位不計入當年股利。
- NVDA 以最新一期官方季度配息年化後再折減 20%，避免過渡年度的新舊配息平均低估後續年度。
- 報價更新依市場使用證交所、Nasdaq 與匯率服務的最新完成資料；配息優先核對投信或公司官方資料。

## Excel 更新來源與匯入

往後請求更新時，以使用者指定的雲端硬碟「投資檔案」資料夾內最近修改的 `投資試算表*.xlsx` 為預設來源；資料夾連結只保存在本機的 `DRIVE_SOURCE.local.md`，不公開到 GitHub。若有多份時間相同而無法判定，先確認要使用哪一份。無法讀取資料夾時，保留現有網站數值，不以舊的本機檔案或附件取代，除非你另行指定。

系統會先驗證 `設定`、`持股現況`、`投資計畫` 三個輸入分頁，再同步更新共用計算核心、桌機版、手機版與部署檔。其他分頁只用來核對結果，不會把儲存格中的文字說明當成系統指令。股價、配息與匯率仍依獨立的市場資料更新流程處理。

```powershell
python scripts/import-workbook.py "C:\路徑\投資試算表_2026-2048.xlsx"
python scripts/import-workbook.py "C:\路徑\投資試算表_2026-2048.xlsx" --apply
```

匯入會保留網站已確認的購車規則：頭期款只使用前一年度銀行期末現金，不因購車出售 00919 或其他股票。匯入完成後再執行 GitHub Pages 發布，即可讓兩個版本同步上線。

### 上傳後自動發布

完成下列一次性設定後，GitHub Actions 每 15 分鐘檢查指定資料夾。只在最新 `投資試算表*.xlsx` 的檔案內容改變時下載、預覽、匯入及測試；成功後同步發布桌機版與手機版。格式錯誤或測試失敗時保留原網站。這是定時檢查，並非上傳當秒即發布；GitHub 排程可能延遲。

1. 建立僅供此流程使用的 Google 服務帳號，啟用 Drive API，並只將「投資檔案」資料夾以「檢視者」權限分享給該帳號；不要設為任何知道連結的人均可存取。
2. 在 GitHub Repository 的 Actions secrets 設定 `DRIVE_FOLDER_ID`（資料夾 ID）及 `GOOGLE_DRIVE_SERVICE_ACCOUNT_JSON`（服務帳號 JSON 金鑰）。金鑰不得提交到公開儲存庫。
3. 將 GitHub Pages 的來源改為「GitHub Actions」，並在 Actions variables 設定 `DRIVE_SYNC_ENABLED=true`。執行一次 `Sync investment workbook from Drive` 與 `Deploy investment Pages`，核對兩個公開網址後才視為啟用完成。

排程位於 `.github/workflows/sync-drive-workbook.yml`，部署位於 `.github/workflows/deploy-pages.yml`。若倉庫連續 60 天沒有活動，GitHub 可能停用公開倉庫的排程，須在 Actions 重新啟用。瀏覽器中的「更新報價」按鈕與市場資料排程維持原有用途，不會取代 Excel 匯入。

## 網站即時更新報價

「更新報價」按鈕比對兩個主要來源，逐檔使用日期較新的資料；同日期股票報價以已完成收盤的 GitHub 快照為準，匯率則採較新更新：

1. Cloudflare Worker 即時抓取並快取市場資料。
2. GitHub Actions 每日產生的 `market-data.json` 備援快照。
兩個主要來源都不可用時，才使用舊版瀏覽器直接查詢作最後回退。

台股收盤價比較證交所 OpenAPI 與當月逐日報價，採用日期較新的有效收盤價；美股收盤價使用 Nasdaq、USD/TWD 使用公開匯率服務；配息由 GitHub 每日快照更新。所有配息仍依確認規則折減 20%，畫面會保留各市場實際交易日期。Worker 程式位於 `worker/`，每日排程位於 `.github/workflows/update-market-data.yml`。

## 本機預覽

以專案根目錄啟動靜態網站後開啟 `/web/` 或 `/mobile/`。
