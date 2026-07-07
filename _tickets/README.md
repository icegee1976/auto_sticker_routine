# 改進工單(Tickets)

每張工單一件窄任務,**先分類:內容 or 工具**,套對應 gate(見 `.claude/CLAUDE.md`)。格式:

- **SPEC** — 目標、類型(內容/工具)、範圍、驗收(對應 gate)、**禁區**
- **DRAFT/PLAN** — executor 的產出 / 做法
- **REVIEW** — reviewer 的鐵律 / 紅海 / 網感 / 程式檢查(無決策權,回 orchestrator 仲裁)
- **收斂 gate**
  - 內容:`new_brief.py --start/--finalize` 通過(證據足)+ 框架 §1 鐵律 + 避紅海/網感 + 安全 + **Frank 人工過目**
  - 工具:`compileall` + `--help` + **`-Mock` 冒煙不燒 API** + 不破壞 preflight/冪等/非互動/**不加 `-Submit`**

`000-baseline.md` 由 orchestrator 首輪盤點產出(現況 vs `HANDOFF_CURRENT.md` + 待改進清單)。
提醒(紅線):永不自動送審、全原創、避紅海、SOP 硬 gate、API 成本用 mock、金鑰不外洩、框架改動需 Frank 授權。
