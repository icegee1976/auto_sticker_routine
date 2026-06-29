# Auto Sticker Routine Current Handoff

Last updated: 2026-06-28, Asia/Taipei

## Repository State

- Local repo: `D:\@CDX_PRJCT\auto_sticker_routine`
- GitHub repo: `https://github.com/icegee1976/auto_sticker_routine`
- Current branch: `codex/daily-sticker-automation`
- Current HEAD: `a03c95a`
- Current PR: `https://github.com/icegee1976/auto_sticker_routine/pull/1`
- PR status at last check: draft, `MERGEABLE`, `CLEAN`
- Working tree before this handoff file: clean

Recent pushed commits:

- `c2aa769` Add daily sticker automation
- `d999772` Merge target repo `main` into the feature branch
- `a03c95a` Add scheduled upload support

## What Is Implemented

The project now has a daily LINE sticker automation pipeline:

- Generates LINE static sticker sets.
- Default production target is 3 sets per day, 24 stickers per set.
- Produces `main.png`, `tab.png`, and numbered sticker PNGs.
- Creates `line-sticker-upload.zip` for LINE Creators Market.
- Creates full project archives with source images, prompts, metadata, manifest, contact sheet, and QA report.
- Maintains theme memory in `runs/theme-memory.json` to avoid repeated topics.
- Supports an assisted LINE Creators Market uploader via Playwright.
- Supports non-interactive uploader mode for scheduled tasks so the process does not block on `input()`.

Main files added or changed:

- `automation/daily_pipeline.py`
- `automation/line_creator_uploader.py`
- `automation/config.example.json`
- `automation/upload-selectors.example.json`
- `tools/run-daily-automation.ps1`
- `tools/install-daily-automation.ps1`
- `.env.example`
- `requirements.txt`
- `README.md`
- `HANDOFF.md`

## Local Config State

The following local-only files exist and are intentionally ignored by git:

- `.env`
- `automation/config.json`
- `automation/upload-selectors.json`

Important: `.env` currently needs a real `OPENAI_API_KEY`.

The production runner now checks for this key before calling OpenAI. If the key is missing or still looks like a placeholder, it stops early and writes a clear log message.

## Scheduled Task

Windows Scheduled Task was installed:

- Task name: `Auto Sticker Daily 5AM`
- Trigger: daily at `05:00`, Asia/Taipei local machine time
- Next run at last check: `2026-06-29 05:00:00`
- User: `FrankYu`
- Logon type: `Interactive`
- Run level: `Limited`
- Working directory: `D:\@CDX_PRJCT\auto_sticker_routine`

Registered action:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "D:\@CDX_PRJCT\auto_sticker_routine\tools\run-daily-automation.ps1" -Config ".\automation\config.json" -Sets 3 -Count 24 -Upload -UploadNonInteractive -UploadFormTimeoutSeconds 300
```

The task generates 3 sets of 24 stickers and then starts the uploader in non-interactive mode.

It does not include `-Submit`, so it does not automatically click the LINE submit/review button.

## Verification Performed

Successful checks:

```powershell
python -m compileall automation
python -m automation.daily_pipeline --help
python .\automation\line_creator_uploader.py --help
python -c "from playwright.sync_api import sync_playwright; p=sync_playwright().start(); b=p.chromium.launch(headless=True); b.close(); p.stop(); print('chromium ok')"
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run-daily-automation.ps1 -Mock -Sets 1 -Count 8
```

Expected production preflight failure, because no real API key is configured yet:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run-daily-automation.ps1 -Sets 3 -Count 24
```

Observed message:

```text
OPENAI_API_KEY is not configured. Add it to D:\@CDX_PRJCT\auto_sticker_routine\.env before running production automation.
```

Recent logs:

- `runs\logs\daily-20260628-144757.log`
- `runs\logs\daily-20260628-144736.log`
- `runs\logs\daily-20260628-144626.log`

## Current Blockers

1. `OPENAI_API_KEY` is not configured.

   The scheduled production job will not generate real stickers until `.env` contains a valid key:

   ```text
   OPENAI_API_KEY=...
   ```

2. LINE Creators Market upload has not been fully verified against the live account form.

   The uploader can open Playwright Chromium and preserve login state in `.line-creator-profile/`, but the actual LINE page flow may require:

   - manual login,
   - two-factor authentication,
   - selector updates in `automation/upload-selectors.json`,
   - manual review before submission,
   - confirmation screens or policy checkboxes.

3. Auto-submit is intentionally disabled.

   The current schedule uploads/fills when possible, but does not pass `-Submit`. This avoids accidental submission before selectors and account flow are proven.

## Important Clarification

Codex can help operate a browser during an active session. The daily 5 AM automation is different: it is a Windows Scheduled Task running local Python and Playwright. Codex does not wake up at 5 AM to operate the computer.

Therefore:

- OpenAI image generation needs `OPENAI_API_KEY` for the local script.
- LINE upload needs the Playwright browser profile to be logged in.
- Full auto-submit should only be enabled after one successful live uploader test.

## Recommended Next Steps

1. Add the real OpenAI key to `.env`.

2. Run one small real generation test:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run-daily-automation.ps1 -Sets 1 -Count 8
   ```

3. Review generated files:

   - `contact-sheet.png`
   - `qa-report.json`
   - `manifest.json`
   - `line-sticker-upload.zip`

4. Run uploader interactively once so the user can log in to LINE Creators Market:

   ```powershell
   python .\automation\line_creator_uploader.py --manifest .\runs\YYYY-MM-DD\set-01-example\manifest.json
   ```

5. Update `automation/upload-selectors.json` if LINE page selectors do not match.

6. After upload fields and review flow are confirmed, optionally reinstall the scheduled task with `-Submit`:

   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\install-daily-automation.ps1 -TaskName "Auto Sticker Daily 5AM" -Time "05:00" -Sets 3 -Count 24 -Upload -UploadNonInteractive -UploadFormTimeoutSeconds 300 -Submit
   ```

## Useful Commands

Check scheduled task:

```powershell
Get-ScheduledTaskInfo -TaskName "Auto Sticker Daily 5AM"
Get-ScheduledTask -TaskName "Auto Sticker Daily 5AM"
```

Run mock test:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run-daily-automation.ps1 -Mock -Sets 1 -Count 8
```

Run production day:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\tools\run-daily-automation.ps1 -Sets 3 -Count 24 -Upload -UploadNonInteractive -UploadFormTimeoutSeconds 300
```

View latest logs:

```powershell
Get-ChildItem .\runs\logs -Filter daily-*.log | Sort-Object LastWriteTime -Descending | Select-Object -First 5
```

Check PR:

```powershell
gh pr view 1 --repo icegee1976/auto_sticker_routine
```

## Session Update 2026-06-28 (Claude, "make the daily routine trustworthy" pass)

Worked in a second clone at `D:\@_Project\@_CLAUDECODE\auto_sticker_routine`
(not Codex's `D:\@CDX_PRJCT\...`). Branch `codex/daily-sticker-automation`.

### Changes (additive, mock-verified, zero API cost)

`automation/daily_pipeline.py`:

- `status.log` ledger written to the run output root. One glanceable line per
  run: `▶` start, `✓` done (with set count, QA statuses, topic keys, dir),
  `⏭` skip, `✗` fail. Lets an overnight run be checked at a glance.
- Same-day idempotency guard: a real (non-mock) run is skipped if
  `run-summary.json` for that date already exists and is non-mock. Stops a
  scheduled-task catch-up from re-billing an already produced day. Override
  with the new `--force` flag. Mock runs are never blocked.
- Production preflight: before any real generation, checks `OPENAI_API_KEY`
  is present and not a placeholder, and that `openai` imports. On failure it
  writes a `✗` status line and exits `2` without calling the API.
- Generation/upload wrapped in try/except so any crash writes a `✗ fail`
  status line before re-raising.

`requirements.txt`:

- `openai>=2.0.0` relaxed to `openai>=1.74.0`. The installed SDK `1.102.0`
  fully supports `images.generate(model="gpt-image-1", size="1024x1024",
  quality="high")` (verified by inspecting the method signature). The old
  pin would have forced an unnecessary upgrade to 2.x on a working machine.

### Findings

- `gpt-image-1` on SDK 1.102.0 also exposes `background="transparent"` +
  `output_format="png"`. A future enhancement could request a transparent
  PNG natively and skip the heuristic `strip_background()` step. Not done
  this pass (out of scope for the trustworthiness work).
- Cost reality for the default schedule: 3 sets x 24 = 72 images/day at
  `quality="high"` 1024x1024 is roughly USD 12-18/day (~USD 400+/month).
  Consider `quality="medium"` or a 1-set validation run before enabling the
  full daily job.

### Verified this pass (no API spend)

```text
python -m compileall automation                                  # OK
python -m automation.daily_pipeline --mock --sets 1 --count 8     # start + done, QA pass
OPENAI_API_KEY=<placeholder> ... (no --mock)                     # start + preflight fail, exit 2
(seed a fake non-mock run-summary) then real run same date       # start + skip, exit 0
```

### Path reconciliation

The pipeline and PowerShell scripts are path-agnostic (`ROOT` /
`Split-Path`), so they run correctly from this clone with no edits. To
schedule from here, run `tools\install-daily-automation.ps1` from this
folder; remove the old `Auto Sticker Daily 5AM` task if it still points at
`D:\@CDX_PRJCT\...`.

### Still open (needs the operator)

1. Put a real `OPENAI_API_KEY` in `.env` (this clone has a placeholder).
2. Decide quality/volume given the cost above.
3. Verify the LINE Creators Market uploader against the live logged-in form;
   enable `--submit` only after one successful assisted upload.
