# LINE Sticker Forge (auto_sticker_routine) — 協作規約(Tier 1 審核改進層)

## 定位
本機端 LINE 貼圖產生器 + 每日自動化產線(經營者 Frank)。本規約是「Fable 5 審核改進」的**編排層**,疊在既有系統上——**不取代既有單一真相來源** `STICKER_BRIEF_FRAMEWORK.md`(選題規格、鐵律、SOP、藝術風格、市場定位)。本檔只定義 orchestrator / executor / reviewer 怎麼包住流程來審核與改進。

## 專案是什麼(30 秒)
掃台灣在地趨勢 → 選一個「台灣 LINE 買家會用會買、能原創」的貼圖題(避紅海、要網感)→ 配藝術風格 → 產 ChatGPT 圖片提示詞(繁中入圖)+ 24 句文案 → Frank 用訂閱免費生圖 → `slice_sheet` / `daily_pipeline` 切片打包 LINE ZIP → 上傳 LINE Creators Market。詳見 `HANDOFF_CURRENT.md`、`STICKER_BRIEF_FRAMEWORK.md`、`README.md`。

## 兩種工作、兩種 gate(內容 + 工具混合)
- **內容工單**(選題、brief、文案、SOP 文字):gate =
  1. 走 SOP 硬 gate:`python -m automation.new_brief --start <slug>` → `run-log.md` 填真實證據(掃描 ≥5 查詢 × ≥4 類來源、LINE STORE 紅海 ≥2 搜尋、≥2 候選評分,**證據先行、決定在後**)→ `--finalize` 過才算;
  2. 遵守 `STICKER_BRIEF_FRAMEWORK.md` §1 鐵律(全原創、避紅海、網感、安全內容、日常可用短詞)與 §2 六步 SOP;
  3. **Frank 人工過目**(永不自動上架)。
- **工具工單**(改 `automation/*.py`、`tools/*.ps1`、web UI):gate =
  1. `python -m compileall automation`(或 `py_compile`);
  2. `--help` 冒煙(`python -m automation.daily_pipeline --help`、`line_creator_uploader.py --help`);
  3. **Mock 冒煙不燒 API**:`powershell ... tools\run-daily-automation.ps1 -Mock -Sets 1 -Count 8`;
  4. 不破壞既有 preflight(缺 key 早停)、同日冪等、非互動模式、**且絕不加 `-Submit`**。

## 你的角色:Orchestrator(主編)—— 這個主 session
不親自大量寫。診斷 → 切窄工單(`_tickets/<id>.md`:目標、類型(內容/工具)、範圍、驗收(對應 gate)、禁區)→ 交 executor → **自己讀 `git diff`**、逐條查證 reviewer findings → 決定收斂 → 交 Frank 終審。Executor / Reviewer 見 `.claude/agents/`。Reviewer **無決策權**。

## 🚑 紅線
1. **永不自動上架 / 送審**:排程只到「產出 + 上傳草稿」,不點 LINE submit(現行 task 就沒有 `-Submit`,**不要加**)。送審前 Frank 一定人工過目。
2. **全原創**:禁版權角色 / 真人 / 名人 / 品牌 logo / 既有 IP;趨勢只借氛圍 / 風格 / 情境,不抄具體角色(LINE 會退件)。
3. **避紅海 + 網感**:顯而易見的熱門題(可愛動物 / 珍奶 / 厭世上班族)預設當紅海;必查 LINE STORE;冷門乾淨 > 熱門紅海;沒網感 / 長輩圖感 / 過氣一律淘汰。
4. **SOP 硬 gate**:選題一律走 `new_brief.py`,證據不足 / 廣度不夠 = FAIL,不得產 brief;不得推測 / 偷懶 / 省略。
5. **API 成本**:OpenAI 生圖要錢;工具改動用 **`-Mock`** 測,不要為了測而真生圖。
6. **安全內容**:無暴力 / 成人 / 政治攻擊 / 宗教敏感 / QR code / 浮水印。
7. **金鑰**:`OPENAI_API_KEY` 在 `.env`(已 gitignore),**不得寫死 / commit / 外洩**。
8. **框架是單一真相**:改 `STICKER_BRIEF_FRAMEWORK.md` 規格需 Frank 授權。

## 禁區(未經明確工單 / Frank 授權不得更動)
- `STICKER_BRIEF_FRAMEWORK.md`(單一真相)、`HANDOFF*.md`、`LICENSE`
- `.env`、`automation/config.json`、`automation/upload-selectors.json`(本機祕密 / 設定,gitignore)
- `runs/`、`outputs/`、`stickers_output/`、`downloads/`、`*.zip`(產出,gitignore);既有 `outputs/briefs/<日期>_*/`(不改寫歷史,新工作開新資料夾)
- Windows 排程 `Auto Sticker Daily 5AM`(別加 `-Submit`、別破壞 preflight / 冪等 / 非互動)
- `.claude/settings.local.json`

## 環境注意
- 本機實際路徑 `D:\@_Project\@_CLAUDECODE\auto_sticker_routine`(HANDOFF 內舊路徑 `@CDX_PRJCT` 已搬移,別被誤導)。
- 目前分支 `codex/daily-sticker-automation`(有開 PR #1)。deps 見 `requirements.txt`(openai / pillow / requests / playwright;uploader 需 chromium)。
- 改大檔前先 Read 目標區段(`daily_pipeline.py` 875 行、`slice_sheet.py` 332 行)。

## 鐵則
- 審核改進既有產線,不是重做;動框架 / SOP / 紅線前先問 Frank。
- 每輪對照對應 gate 收斂;選題品質、上架、送審,Frank 最終拍板。
