# 002【工具】finalize 紅海證據防矇混

狀態:**已派工**(Frank 已核准,2026-07-07)

## SPEC

**背景**:現行 gate 只驗「≥2 條 store.line.me URL 存在」。實際案例(`20260629_excuses-text` 的 run-log)寫「WebSearch(proxy)未見…建議直開上述網址複驗」就過了——貼兩條沒開過的網址即可矇混,違反鐵律 §1.9「必查 LINE STORE」的精神。

**目標**:讓 `--finalize` 驗得出「真的看過搜尋結果頁」。腳本無法證明瀏覽行為,但可以強制證據具體到「沒看過就寫不出來」:

1. **每條 store.line.me 搜尋 URL 須配一條具體觀察**(觀察數 ≥ URL 數):觀察內容至少要有「大約件數(數字)」與「特輯有/無」兩個具體訊號,鼓勵再加前排作品長相一句。
2. **含糊/代跑措辭直接 FAIL**:觀察或 FINDING 中出現「proxy」「代替」「未實開」「未開」「建議複驗」「建議直開」「WebSearch」這類字樣 → 拒絕,錯誤訊息明講「請實際開啟 LINE STORE 搜尋頁,把看到的件數/特輯/前排記下來」。
3. **模板同步**:`RUN_LOG_TEMPLATE` 的紅海段改成 URL 與觀察成對的結構化佔位(欄位怎麼命名、怎麼配對由 executor 提案,但必須讓 `parse_keys` 的既有「KEY: value」行格式能解析,不得重寫解析器)。
4. **錯誤訊息可行動**:每種 FAIL 都要講清楚缺什麼、該去哪補。

**executor 提案空間**:配對機制(順序配對 or 觀察行內帶 q= 關鍵字)、具體訊號的判定寫法(digit 檢查 + 特輯字樣檢查等)由你設計,先在工單 DRAFT/PLAN 寫明設計再動手;設計以「誠實填寫者順暢通過、偷懶者被明確擋下」為準,別做成正則迷宮。

**類型**:工具
**範圍**:僅 `automation/new_brief.py`(驗證邏輯 + `RUN_LOG_TEMPLATE` 紅海段 + `REQUIRED` 中紅海相關鍵的數量)。

**不改(硬性)**:
- 框架層門檻:掃描 5 查詢、≥4 類來源、≥2 URL、≥2 候選——數字一個都不動。
- `parse_keys` / `filled` 解析器本體、掃描/候選/形式/風格段的模板與驗證。
- `STICKER_BRIEF_FRAMEWORK.md`(對照可讀,不可改)。

## 驗收(工具 gate)

1. `python -m compileall automation` 過;`--help` 過。
2. 冒煙(測試件用 `--start ticket002-smoke --date 2099-01-02` 建,測畢整資料夾刪淨):
   - **正例**:誠實填法(2 URL + 2 條具體觀察含件數數字與特輯有無 + 其餘合格證據 + 5 檔)→ PASS。
   - **反例 A**:URL 有、觀察缺(或只有 1 條)→ FAIL,訊息點名缺觀察。
   - **反例 B**:觀察無具體訊號(無數字、無特輯判讀,如只寫「看起來還好」)→ FAIL。
   - **反例 C**:觀察含 proxy 措辭(如「WebSearch 代替,建議複驗」)→ FAIL,訊息要求實開 LINE STORE。
   - **回歸**:001 的案例仍成立——缺 `messages.json` → FAIL 點名;合格全套 → PASS。
3. 歷史 `outputs/briefs/20260629_*` 不重跑、不改寫(舊 run-log 按新規會 FAIL 是預期,歷史歸歷史)。

## 禁區

- 不碰框架、歷史 briefs、`runs/`、`.env`、排程、uploader;不加 `-Submit`。

## DRAFT/PLAN(executor 填)

**設計摘要**

- **配對機制(數量制,不做逐條文字綁定)**:`REDOCEAN_SEARCH_URL` 與 `REDOCEAN_FINDING` 沿用既有 key,不新增 key、不改 `parse_keys`。`RUN_LOG_TEMPLATE` 把兩者改成「一條 URL 接一條 FINDING」交錯排列,讓填寫者自然一對一寫,但驗證邏輯上只做**數量比對**(觀察數 ≥ URL 數),不嘗試用正則把某條 FINDING「精準綁定」到某條 URL——原因:
  - `parse_keys` 是「同 key 全部值依序收集成 list」,無法(也不該)硬解析出「這條 FINDING 對應哪條 URL」,勉強做只會變成正則迷宮且脆弱(填寫順序、換行、註解都可能誤判)。
  - SPEC 原文本身即定義為「觀察數 ≥ URL 數」的**數量**關係,不是要求逐條文字互相引用,數量比對已完整覆蓋規格字面要求。
  - 模板把 URL/FINDING 交錯排列,已經用「版面」引導誠實填寫者一對一寫;偷懶者就算把兩條 FINDING 疊在一起寫也逃不過「數量 + 具體訊號 + 禁語」三道檢查。
- **具體訊號判定(每條 FINDING 個別檢查,不做整體合併判定)**:
  - 「件數(數字)」訊號:`re.search(r"\d", text)`——只要文字裡出現任何阿拉伯數字就算(例如「約 30 件」「12 篇」)。設計理由:規格明講「數字」,用最直接的 digit 存在檢查即可,不需要辨識中文數字(「三十件」不合規格字面要求,且逼填寫者寫阿拉伯數字更好稽核)。
  - 「特輯有/無」訊號:純子字串檢查 `"特輯" in text`。設計理由:不管填「有特輯」或「無特輯」或「沒有特輯」,子字串都含「特輯」二字;只要出現這個詞就代表填寫者確實去查證了「有沒有特輯」這件事,不必用正則抓「有/無」两态,一個子字串檢查就足夠且不會誤殺(不會有人不小心打出「特輯」兩字卻沒查證的情況——這詞不是常見填空詞彙)。
  - 「合格觀察」= 同時滿足數字訊號 + 特輯訊號 + 不含禁語(見下)。合格觀察數 < URL 數 → FAIL,並回報還缺幾條、去哪補。
- **禁語(proxy/代跑)檢查**:針對 `REDOCEAN_FINDING` 的每個已填值(非空、非 `<...>` 佔位)做子字串比對,詞庫:`["proxy", "代替", "未實開", "未開", "建議複驗", "建議直開", "websearch"]`(英文詞用 `.lower()` 不分大小寫比對,中文詞區分不到大小寫故原樣比對)。任何一條命中即整體 FAIL(即使其他條數量/訊號都合格),訊息點名命中的詞與該條內容片段,並明講「請實際開啟 LINE STORE 搜尋頁,把看到的件數/特輯有無/前排作品記下來,不要描述『用什麼工具代替搜尋』」。
  - 為何不會誤殺誠實填寫者:這 7 個詞/片語都是「描述繞過搜尋行為」的用語,一個真的開了 LINE STORE、寫下「約 30 件同類貼圖,無特輯,前三名多為手繪風」的人不會用到這些字——這些詞本身就是「我沒做」的自白,不是誠實觀察會自然出現的詞彙。
- **REQUIRED 字典變動**:拿掉 `"REDOCEAN_FINDING": 1`(固定數量不再適用,因為所需數量現在跟著 URL 數走,由 `cmd_finalize` 另外用數量比對邏輯處理,不再是靜態門檻)。其餘 `REQUIRED` 數字(SCAN_QUERY=5、CANDIDATE=2、REDOCEAN_SEARCH_URL=2 等)完全不動。
- **RUN_LOG_TEMPLATE 步驟3 段落**:改為 URL / FINDING 交錯的結構化佔位(見下方實作),標題註記寫明「每條 URL 配一條具體觀察,需含件數數字 + 特輯有無;請實際開啟頁面,勿用工具代替」。
- **錯誤訊息設計(可行動)**:
  1. 數量不足 → 點名「需要 N 條合格觀察(件數數字 + 特輯有無),目前合格 M 條,還缺幾條」,並提示去對每條 URL 實際開啟頁面補寫。
  2. 命中禁語 → 點名命中的詞 + 內容片段,並要求「請實際開啟 LINE STORE 搜尋頁,把看到的件數/特輯有無/前排作品記下來」。
  3. URL 數不足(既有邏輯不動)沿用原訊息。

**實作明細**

1. `automation/new_brief.py` docstring(檔頭 L1-26):
   - `--start` 說明段:`>=2 LINE STORE red-ocean search URLs` → `>=2 LINE STORE red-ocean search URLs each paired with a concrete observation (item count + whether a themed collection exists)`。
   - `--finalize` 說明段:`the red-ocean key carries >=2 store.line.me URLs` → `each red-ocean URL is paired with a concrete, non-proxy observation (a real count + themed-collection yes/no)`。
2. `RUN_LOG_TEMPLATE` 步驟3 段落:改寫為
   ```
   ## 步驟3 紅海驗證（每條 URL 配一條具體觀察：需含約略件數的數字 + 有/無特輯；請實際開啟 LINE STORE 頁面記錄所見，勿用工具代替搜尋）
   REDOCEAN_SEARCH_URL: <https://store.line.me/search/sticker/zh-Hant?q=關鍵字1>
   REDOCEAN_FINDING: <實開搜尋頁所見：約 N 件同類貼圖；有/無 特輯或作者專頁；(可選)前排作品長相…>
   REDOCEAN_SEARCH_URL: <https://store.line.me/search/sticker/zh-Hant?q=關鍵字2（同義詞）>
   REDOCEAN_FINDING: <實開搜尋頁所見：約 N 件同類貼圖；有/無 特輯或作者專頁；(可選)前排作品長相…>
   REDOCEAN_VERDICT: <開放可做 / 紅海→換題>
   ```
3. `REQUIRED` 字典:移除 `"REDOCEAN_FINDING": 1`(改由 `cmd_finalize` 動態數量比對)。
4. `cmd_finalize`:新增常數 `REDOCEAN_PROXY_PHRASES` 與 helper `_has_proxy_phrase` / `_has_concrete_signal`(或內聯),在既有 `REDOCEAN_SEARCH_URL` 檢查區塊後插入:
   - 對 `keys.get("REDOCEAN_FINDING", [])` 做 `filled()`,得到 `redocean_findings`。
   - 先檢查禁語:任一條命中 → `problems.append(...)`,訊息含命中詞與該條前 40 字。
   - 再檢查合格觀察數:`concrete = [f for f in redocean_findings if not proxy-hit and has digit and "特輯" in f]`;若 `len(concrete) < len(line_urls)` → `problems.append(...)`,訊息含「需要 {len(line_urls)} 條、目前 {len(concrete)} 條、還缺 {N} 條」。
5. 不動:`parse_keys`、`filled`、`SCAN_SOURCE_CATEGORIES`、`MIN_SOURCE_CATEGORIES`、`REQUIRED` 其餘鍵、`BRIEF_FILES`、`cmd_start`、`main`。

**驗收 gate(逐條實測結果)**

1. `python -m compileall automation` → 通過(只重新編譯 `new_brief.py`)。`python -m automation.new_brief --help` → 正常印出 usage。
2. Scratchpad 冒煙(`--start ticket002-smoke --date 2099-01-02`,落在 `outputs/briefs/20990102_ticket002-smoke/`):
   - **正例**:5 條涵蓋 6 類關鍵字的 SCAN_QUERY、2 條 CANDIDATE、2 組 URL+FINDING(各含件數數字與「特輯」字樣)、5 個測試檔全建 → `[PASS] SOP evidence complete: 2 candidates scored, red-ocean checked, all 5 files present.`(exit 0)。
   - **反例 A**(觀察數不足,只留 1 條 FINDING):`[FAIL] ... - REDOCEAN_FINDING: need >=2 concrete observations (...), have 1 — 還缺 1 條:請針對每條 REDOCEAN_SEARCH_URL 實際開啟 LINE STORE 搜尋頁,寫下約幾件同類貼圖、有沒有看到特輯或作者專頁。`(exit 1)——精確點名缺口。
   - **反例 B**(觀察無具體訊號,寫「看起來還好」「感覺競爭不大」):`[FAIL] ... - REDOCEAN_FINDING: need >=2 concrete observations (...), have 0 — 還缺 2 條...`(exit 1)——兩條都不合格,正確判定「無數字、無特輯字樣」。
   - **反例 C**(觀察含 proxy 措辭「WebSearch（proxy）...建議直開上述網址複驗」):`[FAIL]` 兩問題並列——`REDOCEAN_FINDING: contains proxy/placeholder wording ('proxy' in "...") ... 請實際開啟 LINE STORE 搜尋頁,把看到的件數/特輯有無/前排作品記下來,不要描述『用什麼工具代替搜尋』。` + 因禁語命中同時被排除出合格觀察,連帶觸發數量不足訊息(exit 1)。
   - **回歸**(刪除 `messages.json`,其餘全合格):`[FAIL] brief not finalized — 1 problem(s): - missing file: messages.json`(exit 1),與 001 行為一致。
   - 復原正例狀態後重跑 `--finalize` 再次確認 `[PASS]`,而後 `rm -rf` 整個測試資料夾,`ls outputs/briefs | grep 2099` 無輸出(grep exit 1),證實無殘留。
3. **歷史案例唯讀驗證**:`python -m automation.new_brief --finalize outputs/briefs/20260629_excuses-text`(未修改該資料夾任何檔案,`git status --porcelain outputs/briefs/20260629_excuses-text/` 無輸出)→
   ```
   [FAIL] brief not finalized — 5 problem(s):
      - SCAN_QUERY: need 5 filled, have 3 (empty or still a <placeholder>)
      - REDOCEAN_FINDING: contains proxy/placeholder wording ('proxy' in "WebSearch（proxy）未見「婉拒藉口/社恐」主流同題或特輯（對比珍奶有…") — this describes skipping the search, not doing it. 請實際開啟 LINE STORE 搜尋頁,把看到的件數/特輯有無/前排作品記下來,不要描述『用什麼工具代替搜尋』。
      - REDOCEAN_FINDING: need >=2 concrete observations (one per REDOCEAN_SEARCH_URL, each stating an approx item-count number + 有/無特輯), have 0 — 還缺 2 條:請針對每條 REDOCEAN_SEARCH_URL 實際開啟 LINE STORE 搜尋頁,寫下約幾件同類貼圖、有沒有看到特輯或作者專頁。
      - scan breadth: covered 3/4 source categories; still need e.g. ['GoogleTrends/趨勢', '聲量/溫度計', 'LINE熱銷/榜']
      - missing file: messages.json
   ```
   證實「舊式 proxy 證據現在過不了」(此案本來就有其他 001/舊規門檻的既有缺口,一併列出,但重點的 proxy 措辭 FAIL 與觀察數不足 FAIL 皆如預期出現)。

**`git status --porcelain`**:僅 `automation/new_brief.py` 被修改(`M`),`outputs/briefs/` 下無新增/殘留測試資料夾,`20260629_excuses-text/` 無任何變動。

## REVIEW(reviewer 填)

reviewer 檢查(2026-07-07):

- **P2(退件級)**:禁語 `"未開"` 是過寬子字串,誤殺模板自己邀請的誠實觀察——「作者**未開**專頁」「特輯**未開放**」全被判 proxy FAIL,且連鎖觸發觀察數不足,一條誠實觀察吃兩條錯誤。已 scratchpad 復現(改「無作者專頁」即過)。原意「沒實際開搜尋頁」由 `"未實開"` 承擔即可。建議移除或收緊。
- **P3**:digit-only 檢查會擋中文數字寫法(「約三十件」)。DRAFT 已明講是刻意取捨(逼阿拉伯數字利於稽核),列出供仲裁。
- **P3(note)**:「數字 + 特輯」兩訊號可被無意義字串滿足(`0特輯`)——腳本無法證明瀏覽行為的固有極限,SPEC 已承認,非退件理由。
- **無毛病項**:繞過壓測(佔位符/大小寫/URL 過濾/數量錯位)未發現更便宜的繞法;`need_findings=max(len(line_urls),2)` 邊角正確;findings 全空訊息可理解;範圍乾淨(框架數字 5/4/2/2、parse_keys/filled、其他段落未動);compileall 過;無測試殘留;歷史 briefs 與框架未被碰;001 部分未被破壞。

## 收斂

orchestrator(2026-07-07):

- 親讀 diff(含收尾的數量比對段):實作與 DRAFT 設計一致,無夾帶。
- **P2 查證屬實,採納**:從 `REDOCEAN_PROXY_PHRASES` 移除 `"未開"`(保留 `"未實開"`)。修後實測:「約30件同類貼圖,無特輯,作者未開專頁」→ proxy_hit=None、concrete=True(誠實者過);`20260629_excuses-text` 舊 run-log 重跑 `--finalize` 仍 FAIL 5 項(含 'proxy' 禁語命中)——防矇混效力不減。compileall 重跑過。
- **兩個 P3 不採納修改**:中文數字取捨維持(模板佔位已引導「約 N 件」寫法);假觀察編造屬 gate 固有極限,防線是 Frank 終審點開 URL 抽查(docstring 本來就這麼定位)。
- **收斂結果:PASS**。`automation/new_brief.py` 現含 001+002 疊加改動,均未 commit,等 Frank 過目。
