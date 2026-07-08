# LINE Sticker Forge Handoff

## Current State

This project is a local LINE sticker production tool plus a new automation pipeline for daily sticker generation.

The original browser tool remains in:

- `index.html`
- `app.js`
- `styles.css`
- `start.ps1`

The new daily automation is implemented in:

- `automation/daily_pipeline.py`
- `automation/line_creator_uploader.py`
- `automation/config.example.json`
- `automation/upload-selectors.example.json`
- `tools/run-daily-automation.ps1`
- `tools/install-daily-automation.ps1`
- `.env.example`
- `requirements.txt`

Generated output is intentionally ignored by git:

- `runs/`
- `.env`
- `.line-creator-profile/`
- `automation/config.json`
- `automation/upload-selectors.json`

## Main Capabilities

The automation pipeline can:

- Generate daily LINE static sticker sets.
- Default to 3 sets per day and 24 stickers per set.
- Generate transparent PNG assets using OpenAI image generation.
- Produce LINE-ready files: `main.png`, `tab.png`, `01.png` through `24.png`.
- Create `line-sticker-upload.zip` for LINE Creators Market.
- Create `line-sticker-project.zip` with source images, prompts, metadata, manifest, contact sheet, and QA report.
- Validate dimensions, file count, transparency, file size, blank images, accessory image sizes, and exact duplicate output images.
- Maintain persistent theme memory to avoid repeating topics.
- Optionally open an assisted Playwright uploader for LINE Creators Market.

## Setup

Run once from the project root:

```powershell
Copy-Item .\.env.example .\.env
Copy-Item .\automation\config.example.json .\automation\config.json
python -m pip install -r requirements.txt
```

Then edit `.env`:

```text
OPENAI_API_KEY=your_openai_api_key
```

Edit `automation/config.json` for production identity:

- `creator.name`
- `creator.copyright`
- `creator.author`
- `theme_rotation`
- `topic_ideas`
- `style`

## Running

Mock run without OpenAI API usage:

```powershell
.\tools\run-daily-automation.ps1 -Mock -Sets 1 -Count 8
```

Production run:

```powershell
.\tools\run-daily-automation.ps1 -Sets 3 -Count 24
```

Install daily Windows Scheduled Task:

```powershell
.\tools\install-daily-automation.ps1 -Time "08:30" -Sets 3 -Count 24
```

Direct Python entrypoint:

```powershell
python -m automation.daily_pipeline --sets 3 --count 24
```

## Theme Memory

Formal production runs write persistent topic memory to:

```text
runs/theme-memory.json
```

The next run reads that ledger and excludes any previously used `topic_key`.

Important behavior:

- Mock runs do not write to production memory by default.
- Use `--record-mock-memory` only when testing memory behavior.
- Use `--ignore-theme-memory` only for deliberate reruns or testing.
- If unused topics are exhausted, the pipeline stops and asks for more entries in `automation/config.json`.
- If a theme has no English `slug`, `daily_pipeline.py` creates a stable hash-based key from its title/subject so Chinese-only topics still get distinct memory keys.

Memory test example:

```powershell
python -m automation.daily_pipeline --mock --record-mock-memory --sets 3 --count 8 --output-dir .\runs\memory-test --date 2026-06-28
python -m automation.daily_pipeline --mock --record-mock-memory --sets 3 --count 8 --output-dir .\runs\memory-test --date 2026-06-29
```

Expected result: `runs/memory-test/theme-memory.json` contains six unique `topic_key` values.

## Output Layout

For a run date such as `2026-06-28`, output goes under:

```text
runs/2026-06-28/
```

Each set folder contains:

- `line-upload/`
- `source/`
- `line-sticker-upload.zip`
- `line-sticker-project.zip`
- `contact-sheet.png`
- `manifest.json`
- `metadata.json`
- `prompts.json`
- `qa-report.json`

Daily summary:

```text
runs/YYYY-MM-DD/run-summary.json
```

Upload queue:

```text
runs/upload-queue.jsonl
```

## LINE Creators Market Upload

LINE Creators Market does not expose a stable public sticker-upload API in this project. The implemented path is an assisted browser uploader.

Install Chromium runtime once:

```powershell
python -m playwright install chromium
```

Run uploader:

```powershell
python .\automation\line_creator_uploader.py --manifest .\runs\YYYY-MM-DD\set-01-example\manifest.json
```

Behavior:

- Uses `.line-creator-profile/` to preserve login state.
- Opens LINE Creators Market in a visible browser.
- Waits for manual login / navigation to the new item form.
- Attempts to attach the ZIP and fill metadata.
- Does not click submit by default.
- Add `--submit` only after selectors are verified.

If LINE page selectors change, copy and edit:

```powershell
Copy-Item .\automation\upload-selectors.example.json .\automation\upload-selectors.json
```

## Verification Already Performed

Commands run successfully:

```powershell
python -m compileall automation
python -c "import json; json.load(open('automation/config.example.json', encoding='utf-8')); print('config json ok')"
python -m automation.daily_pipeline --help
python .\automation\line_creator_uploader.py --help
.\tools\run-daily-automation.ps1 -Mock -Sets 3 -Count 8
python -m automation.daily_pipeline --mock --sets 1 --count 24 --date 2026-06-27
```

Memory behavior verified with two mock dates:

- `2026-06-28`: 3 unique topics
- `2026-06-29`: 3 different unique topics
- QA status: all generated mock sets passed

## Known Constraints

- Real generation requires `OPENAI_API_KEY`.
- Real generation uses network access and may incur API cost.
- LINE upload is assisted browser automation, not a fully headless official API.
- Final review/submission should remain human-confirmed unless selectors and account flow are tested.
- The generated `runs/` artifacts are ignored by git, so copy them elsewhere if long-term archive outside this machine is required.

## Recommended Next Steps

1. Fill production identity in `automation/config.json`.
2. Expand `topic_ideas` before running many production days.
3. Run one real set with `-Sets 1 -Count 8` to check visual quality and cost.
4. Review `contact-sheet.png`, `qa-report.json`, and `manifest.json`.
5. Run a full production day with `-Sets 3 -Count 24`.
6. Test `line_creator_uploader.py` manually before enabling any `--submit` flow.
