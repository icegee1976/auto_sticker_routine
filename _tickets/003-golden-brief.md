# 003【內容】強化 gate 後第一篇「金樣」brief

狀態:**已派工**(Frank 已核准,2026-07-07)

## SPEC

**目標**:在 001+002 強化後的硬 gate 下,走一次**完整、真實**的六步 SOP,產出一篇可交 Frank 生圖的 brief,作為新標準的範本(金樣)。

**流程(嚴格依 STICKER_BRIEF_FRAMEWORK.md,單一真相,不得改它)**:
1. `python -m automation.new_brief --start <slug> --date 2026-07-07` 開資料夾。
2. **真實掃描**(§2 步驟 1):≥5 條查詢、橫跨 ≥4 類來源(脆/Threads、Dcard/PTT、Google Trends/趨勢、聲量/溫度計、流行語/迷因、LINE 熱銷/榜),過去 7–14 天優先、繁中查詢。**證據先行**:先搜完、把真實所得填進 run-log.md,才准評分。
3. ≥2 候選七維評分(§2 步驟 2,明細寫 sources.md),過氣/長輩圖感/業配感硬性淘汰。
4. **紅海驗證(§2 步驟 3)**:實開 ≥2 個 `store.line.me/search/sticker/zh-Hant?q=…` 同義詞搜尋,每條 URL 記一條具體觀察(約略件數數字 + 特輯有無 + 前排長相)。**禁止用其他搜尋代替;抓不到頁面就如實回報,不得編造數字**——編造 = 本工單直接作廢。
5. 表現形式判斷(§2 步驟 3.5):問「爆點是角色、一句話/情緒,還是畫面?」——**別反射選角色**;純文字型跳出角色紅海迴圈。張數 8/16/24/32/40 依內容量定,不硬湊 24。
6. 風格匹配(§4;純文字型用文字藝術風格庫)→ 產 §6 全套五檔:`brief.md`、`chatgpt-prompts.md`(§5 綠幕網格、繁中入圖)、`metadata.md`、`messages.json`、`sources.md`。
7. 鐵律 §1 逐條自檢 → `python -m automation.new_brief --finalize outputs/briefs/20260707_<slug>` 必須 PASS。

**類型**:內容
**範圍**:僅新資料夾 `outputs/briefs/20260707_<slug>/` + run-log。**不生圖、不上傳、不送審、不碰 .env**。

**執行注意**:executor agent 無 Web 工具,本單由 general-purpose agent 以 executor 規則執行(orchestrator 決定,記錄於此)。

## 驗收(內容 gate)

1. `--finalize` PASS(5 查詢×4 類、≥2 候選、≥2 URL+具體觀察、五檔齊)。
2. 鐵律 §1 逐條自檢寫進 run-log;reviewer 獨立挑毛病(抄襲/紅海/網感/過氣)。
3. 證據真實性:sources.md 的來源可回查;紅海觀察與 LINE STORE 實況相符(orchestrator 抽查)。
4. **Frank 人工過目才算收**。

## 禁區

- 全原創(無 IP/真人/品牌);趨勢只借氛圍/情境。
- 顯而易見熱門題(可愛動物/珍奶/厭世上班族)預設紅海;冷門乾淨 > 熱門紅海。
- 無暴力/成人/政治/宗教/QR/浮水印。
- 不改框架、不動歷史 briefs、不碰 runs//.env/排程/uploader。

## DRAFT/PLAN(executor 填)

**執行日**:2026-07-07(general-purpose agent 以 executor 規則執行,具 Web 工具)
**產出**:`outputs/briefs/20260707_typhoon-dayoff/`(run-log + 五檔齊)

### 選題過程(證據先行)
1. **掃描 6 類來源 ×7 條真實查詢**(WebSearch ×6 + WebFetch dailyview.tw 迷因版):脆/Threads、Dcard/PTT、Google Trends/熱搜、聲量/溫度計、流行語/迷因、LINE 熱銷榜。關鍵所得:7/6-7 全台 38 度橙色燈號;**颱風巴威 7/9 晚逼近、7/10-11 影響最劇**(7/6 氣象新聞);颱風季展望已發布;迷因面為高麗菜煮蛋那桌/初級大人/班味等;LINE 榜長年角色 IP(白爛貓/咖波)盤據。
2. **3 候選七維評分**:A 颱風假求放假(純文字)90 / B 熱到融化(純文字)78 / C 電風扇擬人(角色)75 → 取 A。
3. **硬性淘汰(未進評分)**:班味/厭世上班族(預設紅海)、初級大人(年初梗恐退燒)、高麗菜煮蛋那桌(5 月梗+難轉短詞)、YBSG/統神(涉真人)。

### 紅海觀察摘要(store.line.me 站內搜尋,2026-07-07 實測件數)
`颱風假` **30 件**無特輯、前排全角色型零純文字 → 乾淨可切入;`颱風` 303 件(天氣泛用角色);`好熱` 1343 件(B 降權主因);輔查 `電風扇` 66、`熱死` 84、`熱到融化` 62、`夏天 文字` 30。
**方法誠實申報**:搜尋頁結果區 JS 渲染抓不到,改讀同站官方搜尋 API(`store.line.me/api/search/sticker`,即該頁自身資料源)記 totalCount+前排作品,非第三方代查;Google Trends 即時熱搜榜動態頁抓不到當日字詞,時機判斷以氣象新聞+警特報為據(已記於 sources.md)。

### 形式/張數/風格決策
純文字型(爆點=「放假嗎?求放假!」的一句話情緒,非角色;跳出角色紅海)、**16 張**(強句 16,到 24 開始湊弱句,不硬湊)、文字藝術風格庫「台味潑墨毛筆×招牌字」+風雨飛白,主墨深靛藍避黑避綠,4欄×4列 2048×1664 綠幕網格。

### finalize 輸出
```
[PASS] SOP evidence complete: 3 candidates scored, red-ocean checked, all 5 files present.
       outputs/briefs/20260707_typhoon-dayoff
```

## REVIEW(reviewer 填)

reviewer(2026-07-07,orchestrator 已先行網路抽查證據屬實,reviewer 專注框架合規與內容品質):

- **P2-1**:巴威即時性被計入新鮮度 10/10 與賣點,但送審 1-2 週時差使單顆颱風熱度不可捕捉——分數輕微灌水,pitch 混淆「即時熱度」與「交付能力」;真正撐題的是常青颱風季(該論證成立)。
- **P2-2**:金樣寫「切片工具(16 格模式)/切片器可直接辨識」,但 `slice_sheet.py` 預設 `--cols 6 --rows 4` 且不自動偵測格數——照字面操作 16 格圖會切錯。金樣應給確切指令。
- **P3**:①紅海只查主題未查風格(毛筆字類擁擠度未驗);②災害題材慶祝句(放假啦/睡到飽/耍廢中)在真實災情期有語氣風險,屬上架時機判斷非內容硬傷;③紅海方法用同站 API 而非渲染頁,誠實申報、擦邊字面,建議仲裁確認;④metadata Description 自報 148 實測 149。
- **已驗證無毛病**:鐵律 §1 逐條過(全原創、安全、2-4 字短詞、16 格可變化;真人梗只在淘汰名單);SOP 六步合規、evidence-first 無形式化痕跡;§5 網格數學正確(4×4 2048×1664 單格 512×416 = 6×4 版同規格);五檔 16 句完全一致;metadata 字數合規;16 vs 24 取捨合理;finalize reviewer 實跑 PASS。

## 收斂

orchestrator(2026-07-07):

- **證據抽查(親自,網路)**:①LINE STORE API `颱風假` totalCount=30、CREATORS 30/OFFICIAL 0、前排作品名與 run-log 逐字吻合;②颱風巴威屬實(7/2 生成、估 7/9 接近、7/10-11 影響最劇、恐今年最強,公視/UDN/大紀元多源)。**證據真實,無編造。**
- **P2-1 採納**:新鮮度 10→9(理由改掛常青季,巴威=需求示範不計即時分),總分 90→89、名次不變;brief §2 明寫「巴威這輪趕不上,賺的是常青季」。run-log/sources/brief 三處同步修正,留審計註記。
- **P2-2 採納**:brief §7 與 chatgpt-prompts 下游備忘補確切指令 `python -m automation.slice_sheet --sheet <大圖.png> --cols 4 --rows 4`(旗標經 grep slice_sheet.py:302-303 確認),移除「可直接辨識」過度承諾。
- **P3①採納**:orchestrator 補跑風格向紅海(`毛筆字` 334 件,前排生日/早安/姓氏書法,零颱風題)寫入 sources.md;差異化定位修正為「主題×風格組合空白」。
- **P3②採納**:brief 新增 §8 上架時機備註 + metadata 風險備註(災情期語氣風險,Frank 判斷)。
- **P3③裁定接受**:同站官方搜尋 API = 搜尋頁自身資料源,一手資料、已誠實申報、經抽查屬實;不算「代替搜尋」。
- **P3④已修**(148→149)。
- 修正後 `--finalize` 重跑 **PASS**。
- **收斂結果:PASS,交 Frank 終審**(內容 gate 最後一關:人工過目)。順帶記錄:reviewer 發現框架 §5/§6 字面殘留「24 句」與 §3.5 彈性張數不一致——框架是禁區,若要對齊需 Frank 授權,建議列入後續工單。
