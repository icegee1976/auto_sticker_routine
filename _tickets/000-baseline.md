# 000 — Baseline 盤點與工單疊(2026-07-07,orchestrator 首輪)

> 唯讀盤點:未改任何內容/程式、未生圖、未上傳、未碰 `.env`。等 Frank 審核後才開工。

---

## 一、現況(6 句)

1. **系統現況**:雙軌健在——內容側是《STICKER_BRIEF_FRAMEWORK.md》選題框架 + `new_brief.py` SOP 硬 gate(brief 產出在 `outputs/briefs/`),工具側是 `daily_pipeline` / `slice_sheet` / uploader / web UI,本輪健康檢查(compileall、三個 `--help`、`-Mock -Sets 1 -Count 8`)**全綠**,status.log / 冪等 / preflight 機制都在動。
2. **真實產線**是「ChatGPT 免費生綠幕大圖 → 切片工具 → 手動上傳 LINE」,付費 API 路徑(daily_pipeline 的 OpenAI 段)依框架 §9 保留為選配、預設不用,所以 HANDOFF 裡的「OPENAI_API_KEY 未設」**其實不是現行 blocker**。
3. **選題品質明顯進化中**:6/29 的五篇裡,早期的 `boba-mascot`(珍奶)按現行鐵律 §1.9 就是紅海(後來的 run-log 也確實把手搖杯候選淘汰了),且 5 篇中只有 `excuses-text` 有 run-log,其餘 4 篇產於硬 gate 之前、無證據紀錄。
4. **但唯一那篇 run-log 放今天的 gate 會 FAIL**:只有 3 條掃描查詢(現行要求 ≥5 條 × ≥4 類來源),紅海驗證寫明是「WebSearch(proxy)」沒實開 LINE STORE 網址——gate 目前只檢查 URL 行數,驗不出「有沒有真的看過」。
5. **目前 blocker**:(a) uploader 未對 LINE 活表單驗證過(需 Frank 在場登入,selectors 可能全要調);(b) 舊排程 `Auto Sticker Daily 5AM` 登記的工作目錄是已搬走的 `D:\@CDX_PRJCT\...`,可能天天 5 點在打一個死路徑;(c) gate 程式與框架有三處漂移(見下)。
6. **最值得改進 = 選題 SOP gate 的證據品質**(投報最高、零紅線風險、直接決定 brief 能不能信),其次是走一次完整硬 gate 產「金樣」brief;切片/打包與 web UI 已經強,暫不動;uploader 需 Frank 在場,排後。

## 二、健康檢查結果(2026-07-07,零 API 花費)

| 檢查 | 結果 |
|---|---|
| `python -m compileall automation` | ✅ 無錯誤 |
| `python -m automation.daily_pipeline --help` | ✅(`--force` / 冪等 / 非互動旗標齊全,無 `-Submit` 預設) |
| `python .\automation\line_creator_uploader.py --help` | ✅ |
| `python -m automation.new_brief --help` | ✅(`--start` / `--finalize` 雙模式) |
| `tools\run-daily-automation.ps1 -Mock -Sets 1 -Count 8` | ✅ ▶→8 張 mock→QA pass→✓,寫入 `runs/2026-07-07/` |
| run-log SOP 證據抽查(`20260629_excuses-text`) | ⚠️ 3 條查詢(現行門檻 5)、紅海用 proxy 搜尋未實開 LINE STORE;屬硬 gate 上線前的補跑件,歷史不改,但**新 brief 不得比照** |

### 發現的 gate ↔ 框架漂移(工單 001/002 的依據)
- `new_brief.py` docstring 寫「>=3 scan queries」,實際 `REQUIRED["SCAN_QUERY"]=5` —— 文件會把 executor 帶偏。
- `BRIEF_FILES` 只驗 4 檔(brief / chatgpt-prompts / metadata / sources),框架 §6 還要求 `messages.json` —— 現有 brief 全都沒產這檔。
- 紅海證據只驗「≥2 條 store.line.me URL 存在」,不驗觀察內容 —— 貼兩條沒開過的網址就能過,與鐵律 §1.9「必查」精神不符。

---

## 三、工單疊(依 投報率 × 踩紅線風險 排序)

### 001【工具】new_brief.py 與框架對齊(docstring + 必要檔清單)⭐ 建議先做
- **目標**:消除 gate 程式與單一真相的三處漂移中的前兩處——docstring「>=3」改為與 `REQUIRED` 一致(5 查詢 × 4 類);`BRIEF_FILES` 加入 `messages.json`(依框架 §6,**不是改框架**,是讓 gate 追上框架)。
- **範圍**:僅 `automation/new_brief.py`(docstring、常數、run-log 模板文字)。
- **驗收(工具 gate)**:`compileall` 過;`new_brief --help` 過;在 scratchpad 用 `--start` 開測試件 → 填最小合格證據 → `--finalize` PASS;故意缺 `messages.json` → FAIL。不碰 `runs/` 正式區、不動歷史 briefs。
- **禁區**:不改 `STICKER_BRIEF_FRAMEWORK.md`、不動 `outputs/briefs/` 歷史、不碰排程/uploader。
- **投報**:高(半小時內、零紅線風險、防 executor 被錯 docstring 帶偏)。

### 002【工具】finalize 紅海證據防矇混
- **目標**:讓 `--finalize` 驗得出「真的查過 LINE STORE」:每條 `REDOCEAN_SEARCH_URL` 須對應一條具體觀察(件數 / 有無特輯 / 前幾名長相),`REDOCEAN_FINDING` 不得只寫「用 WebSearch 代替」;具體驗法(行數對應 or 關鍵欄位)由 executor 提案、orchestrator 審。
- **範圍**:僅 `automation/new_brief.py` 驗證邏輯 + run-log 模板。
- **驗收(工具 gate)**:`compileall`;scratchpad 正反例各一(足證據 PASS / proxy 式含糊 FAIL);不影響 001 已過的案例。
- **禁區**:同 001;門檻數字(5 查詢、2 URL、2 候選)不動——那是框架層,要調需 Frank。
- **投報**:高(直接堵住「假查證」這條最大品質漏洞)。

### 003【內容】走完整硬 gate 產一篇「金樣」brief
- **目標**:硬 gate 強化後(001、002 落地),用今天日期跑一次完整 SOP:`new_brief --start <slug>` → 真實掃描 ≥5 查詢 × ≥4 類 → ≥2 候選七維評分 → LINE STORE 紅海 ≥2 搜尋(附具體觀察)→ 表現形式判斷(§2 步驟 3.5,別反射選角色)→ 產 §6 全套檔(含 `messages.json`)→ `--finalize` PASS。
- **範圍**:新資料夾 `outputs/briefs/20260707_<slug>/`,不動歷史。
- **驗收(內容 gate)**:`--finalize` PASS + 鐵律 §1 逐條自檢 + reviewer 挑毛病 + **Frank 人工過目才算收**。不生圖、不上傳。
- **禁區**:全原創、避紅海、無過氣/長輩圖感;證據先行、決定在後;不得推測/偷懶/省略。
- **投報**:最高的實際產值(這是本業),但排在 001/002 後,讓它成為新標準下的第一篇範本。

### 004【內容】存量 brief 體檢報告(唯讀)
- **目標**:對 6/29 四篇無 run-log 的 brief(`text-threads-slang` / `lowbatt-mascot` / `boba-mascot` / `summer-whine`)出一頁「上 / 補證後上 / 淘汰」建議:逐篇對照現行鐵律(紅海、網感、過氣)給結論與理由,直接可執行——例如 boba 按 §1.9 應建議淘汰,lowbatt(冷門擬人物)可能只差補紅海證據。
- **範圍**:唯讀分析,報告寫 `_tickets/004-report.md`;**不改寫任何歷史資料夾**。
- **驗收(內容 gate)**:每篇結論附框架條文依據;要補證的列出具體待跑的 LINE STORE 查詢;Frank 拍板。
- **禁區**:不動 `outputs/briefs/` 任何檔案。
- **投報**:中高(lowbatt 已切好 24 張 line-upload + ZIP,判定能上就是現成收成)。

### 005【工具】排程任務盤點(唯讀)
- **目標**:`Get-ScheduledTask` / `Get-ScheduledTaskInfo` 查 `Auto Sticker Daily 5AM` 現指向哪個路徑、近況(上次結果碼)。HANDOFF 顯示它登記在已搬走的 `D:\@CDX_PRJCT\...`——若屬實,天天 5 點在空跑。**只出報告**;停用 / 重裝(從本 clone、仍不加 `-Submit`)/ 乾脆移除(既然付費路徑不用)三選一由 Frank 拍板。
- **範圍**:唯讀查詢 + 一頁報告。
- **驗收**:報告含任務現狀原文 + 三個選項的影響說明。
- **禁區**:紅線——不 Register / Unregister / 改動任何排程,不加 `-Submit`。
- **投報**:中(消除一個每日空轉的未知數,幾分鐘的事)。

### 006【工具】uploader 活體驗證(擱置,需 Frank 在場)
- **目標**:Frank 有空登入 LINE Creators Market 時,跑一次互動式 uploader 對活表單,校 `upload-selectors.json`。**只填表不送審**(絕不 `--submit`)。
- **擱置原因**:需人工登入 + 2FA,無法由 executor 單獨完成;且現行流程手動上傳可用,不急。
- **禁區**:紅線 §1——永不自動送審。

---

## 四、建議

**先做 001**(最小、零風險、讓 gate 文件與現實一致),同輪或緊接著 002(堵假查證),然後 003 產金樣 brief——這條「先修尺、再量布」的順序確保之後每篇 brief 的證據都可信。004、005 是便宜的唯讀收成,可穿插;006 等 Frank 排時間。

等 Frank 審核本清單後才派 executor 開工。
