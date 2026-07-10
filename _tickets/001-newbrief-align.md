# 001【工具】new_brief.py 與框架對齊(docstring + 必要檔清單)

狀態:**已派工**(Frank 已核准,2026-07-07)

## SPEC

**目標**:消除 `automation/new_brief.py` 與單一真相 `STICKER_BRIEF_FRAMEWORK.md` 的漂移。兩件事:
1. **文件對齊實際門檻**:docstring 寫「>=3 scan queries」「the 4 brief files」,實際 `REQUIRED["SCAN_QUERY"]=5` 且需橫跨 ≥4 類來源。所有人類可讀文字(docstring、CLI 提示、PASS/FAIL 訊息)必須與 `REQUIRED` / `MIN_SOURCE_CATEGORIES` / `BRIEF_FILES` 一致。
2. **必要檔加入 `messages.json`**:框架 §6 輸出規格含 `messages.json`(訊息句依序,切片/命名對應用),`BRIEF_FILES` 目前只驗 4 檔。加入後 `--finalize` 缺它即 FAIL。這是讓 gate 追上框架,**不是改框架**。

**精確改動點**(不得超出):
- L12:`>=3 scan queries` → 與實際一致(5 條、橫跨 ≥4 類來源、≥2 條 store.line.me 網址)
- L18:`the 4 brief files exist` → 5 檔(含 messages.json)
- L33:`BRIEF_FILES` 加 `"messages.json"`
- L125:`write the 4 brief files` → 對齊
- L165:`all 4 files present` → 對齊(建議改為動態 `len(BRIEF_FILES)` 或直接寫 5)
- 若 `RUN_LOG_TEMPLATE` 或 `--start` 輸出還有其他過時數字,一併對齊(僅限文字,不改驗證邏輯)

**類型**:工具
**範圍**:僅 `automation/new_brief.py`。
**不改**:`REQUIRED` 門檻數字、`SCAN_SOURCE_CATEGORIES`、`MIN_SOURCE_CATEGORIES`、驗證邏輯本體(002 才動)、`RUN_LOG_TEMPLATE` 的欄位結構。

## 驗收(工具 gate)

1. `python -m compileall automation` 過。
2. `python -m automation.new_brief --help` 過。
3. scratchpad 冒煙(**不得寫進 `outputs/briefs/` 正式區**;`--start` 會寫死 `ROOT/outputs/briefs/`,測試件用 `--start ticket001-smoke --date 2099-01-01` 之類的明顯測試日期建立,驗完整個資料夾刪除):
   - 填滿最小合格證據 + 建立 5 檔(含 `messages.json`)→ `--finalize` **PASS**;
   - 刪掉 `messages.json` → `--finalize` **FAIL** 且錯誤訊息點名 `missing file: messages.json`;
   - 測畢清乾淨測試資料夾。
4. grep 全檔不再有「3 queries」「4 brief files」「4 files」殘留。

## 禁區

- 不碰 `STICKER_BRIEF_FRAMEWORK.md`、歷史 `outputs/briefs/20260629_*`、`runs/`、排程、uploader、`.env`。
- 不加 `-Submit`、不破壞既有 preflight/冪等。

## DRAFT/PLAN(executor 填)

**改動範圍**:僅 `automation/new_brief.py`,共 5 處編輯(對應 SPEC 的 L12/L18/L33/L125/L165,行號因插入略有偏移):

1. docstring `--start` 說明段(原 L10-13):`>=3 scan queries, >=2 scored candidates, a LINE STORE red-ocean search URL` → 改為 `5 scan queries spanning >=4 source categories, >=2 scored candidates, >=2 LINE STORE red-ocean search URLs`。
2. docstring `--finalize` 說明段(原 L15-20):`the red-ocean key carries a store.line.me URL` → `carries >=2 store.line.me URLs`;`the 4 brief files exist` → `the 5 brief files exist (brief.md, chatgpt-prompts.md, metadata.md, sources.md, messages.json)`。
3. `BRIEF_FILES`(原 L33):加入 `"messages.json"`,現為 `["brief.md", "chatgpt-prompts.md", "metadata.md", "sources.md", "messages.json"]`。
4. `cmd_start` 的提示文字(原 L124-125):`write the 4 brief files` → 改為動態 `write the {len(BRIEF_FILES)} brief files ({', '.join(BRIEF_FILES)})`,不寫死數字,自動跟著 `BRIEF_FILES` 走。
5. `cmd_finalize` 的 PASS 訊息(原 L165):`all 4 files present` → 改為動態 `all {len(BRIEF_FILES)} files present`。

**未動**:`REQUIRED`(數字仍是 SCAN_QUERY=5、CANDIDATE=2 等)、`SCAN_SOURCE_CATEGORIES`、`MIN_SOURCE_CATEGORIES`、`RUN_LOG_TEMPLATE` 欄位結構、驗證邏輯本體(`parse_keys` / `filled` / `cmd_finalize` 的檢查流程)。`STICKER_BRIEF_FRAMEWORK.md` 完全未碰。

**Gate 自檢(逐條實測)**:

1. `python -m compileall automation` → 通過,只重新編譯 `new_brief.py`(其餘 `.pyc` 已是最新,無錯誤)。
2. `python -m automation.new_brief --help` → 正常印出 usage,含 `--start` / `--finalize` / `--date`。
3. Scratchpad 冒煙(`--start ticket001-smoke --date 2099-01-01`,落在 `outputs/briefs/20990101_ticket001-smoke/`):
   - `--start` 印出的提示已變成 `write the 5 brief files (brief.md, chatgpt-prompts.md, metadata.md, sources.md, messages.json)`,證實提示與 `BRIEF_FILES` 同步。
   - 填滿 run-log.md(5 條 SCAN_QUERY 文字涵蓋脆/dcard/google 趨勢/流行語/LINE 熱銷,共 6 類關鍵字全中;2 條 REDOCEAN_SEARCH_URL 皆為 `store.line.me` 網址;2 條 CANDIDATE;其餘必填鍵各 1,皆無 `<...>` 佔位),並建立 5 個測試檔(brief.md / chatgpt-prompts.md / metadata.md / sources.md / messages.json,內容皆為 `ticket001 smoke test`)。
   - `--finalize` → `[PASS] SOP evidence complete: 2 candidates scored, red-ocean checked, all 5 files present.`(exit 0)。
   - 刪除 `messages.json` 後再 `--finalize` → `[FAIL] brief not finalized — 1 problem(s): - missing file: messages.json`(exit 1),訊息精確點名。
   - 測畢用 `rm -rf` 整個刪除 `outputs/briefs/20990101_ticket001-smoke/`,`ls outputs/briefs | grep 2099` 確認無殘留。
4. grep 全檔搜尋 `3 scan queries|the 4 brief files|all 4 files|4 brief files|>=3 scan` → No matches found,確認舊數字殘留已清除。

**`git status --porcelain`**:僅 `automation/new_brief.py` 被修改(`M`),沒有其他檔案異動或殘留測試資料夾;`git diff --stat` 顯示 `1 file changed, 11 insertions(+), 9 deletions(-)`。

## REVIEW(reviewer 填)

reviewer 逐條檢查(2026-07-07):

1. **夾帶改動**:無。diff 僅 5 處,`REQUIRED` / `SCAN_SOURCE_CATEGORIES` / `MIN_SOURCE_CATEGORIES` / 驗證邏輯 / `RUN_LOG_TEMPLATE` 結構皆未動。
2. **文字 vs 行為一致**:逐條核對通過;動態 `len(BRIEF_FILES)` 寫法優於寫死數字,之後不會再漂移。grep 舊數字殘留 = 無。
3. **messages.json 對齊框架 §6**:相符(框架 §6 正是這 5 檔;順序不同但驗證與順序無關)。框架檔未被碰。
4. **破壞檢查**:compileall EXIT=0;git status 僅 `new_brief.py` 修改;`outputs/briefs/` 無測試殘骸。
5. **鐵律/紅線**:無疑慮。

**P3(唯一 finding)**:`RUN_LOG_TEMPLATE` 第 40 行 gate 摘要「紅海鍵有 store.line.me 網址」未標「≥2」(正文已正確標 ≥2),精度略鬆,非矛盾、非阻擋。

## 收斂

orchestrator(2026-07-07):

- 親自讀過 `git diff`,五處改動與 SPEC 一一對應,無夾帶——與 reviewer 結論一致。
- reviewer 唯一 P3 已查證屬實,屬 SPEC「模板內過時/不精確文字一併對齊」範圍,由 orchestrator 直接補上「≥2 個」三字(僅字串,無邏輯變動),補後重跑 `compileall` + `--help` 通過。
- **收斂結果:PASS**。最終 diff = `automation/new_brief.py` 1 檔(docstring 兩處、BRIEF_FILES、cmd_start 提示、PASS 訊息、模板摘要行,共 6 處文字級改動)。未 commit,等 Frank 過目後指示。
