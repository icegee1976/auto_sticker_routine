"""SOP-enforcement scaffolder + validator for sticker briefs.

The topic-selection SOP (STICKER_BRIEF_FRAMEWORK.md) is agent-driven, so a
script cannot PROVE a web search happened -- but it CAN refuse to finalize a
brief until the *evidence* is recorded and placeholder-free. That turns
"did I skip a step?" into "is the evidence in the file?", which is checkable in
seconds (Frank can click the store.line.me URLs to spot-check).

Usage:
    python -m automation.new_brief --start <slug> [--date YYYY-MM-DD]
        Create outputs/briefs/<date>_<slug>/ with a run-log.md whose required
        evidence fields must be filled: 5 scan queries spanning >=4 source
        categories, >=2 scored candidates, >=2 LINE STORE red-ocean search URLs
        each paired with a concrete observation (item count + whether a
        themed collection exists), a format decision, a style.

    python -m automation.new_brief --finalize <brief-dir>
        HARD GATE. Exit 0 only if every required key has real content (no <...>
        placeholders), each red-ocean URL is paired with a concrete, non-proxy
        observation (a real count + themed-collection yes/no), there
        are >=2 candidates, and the 5 brief files exist (brief.md,
        chatgpt-prompts.md, metadata.md, sources.md, messages.json). Otherwise
        exit 1 and list exactly what is missing. A brief that has not passed
        --finalize does not count.

Rule: evidence first, decision last. Do the searches and paste raw results into
run-log.md BEFORE scoring/choosing -- that is what stops post-hoc justification.
"""
from __future__ import annotations

import argparse
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BRIEF_FILES = ["brief.md", "chatgpt-prompts.md", "metadata.md", "sources.md", "messages.json"]

RUN_LOG_TEMPLATE = """# SOP 執行紀錄 — {slug}（{date}）

> 硬性 gate：`python -m automation.new_brief --finalize {reldir}` 會檢查下列每個
> 必填鍵有真實內容、紅海鍵有 ≥2 個 store.line.me 網址且各配一條具體觀察（件數數字＋特輯有無，不得用工具代替搜尋）、候選 ≥2、無 `<...>` 佔位；缺一即拒絕。
> **證據先行、決定在後**：先把搜尋做完、把結果貼上，才准評分選題。

## 步驟1 掃描（≥5 查詢，需橫跨 ≥4 類來源；仿 KOL 工具法）
# 來源類別（覆蓋 ≥4）：脆/Threads、Dcard/PTT、GoogleTrends/趨勢、聲量/溫度計、流行語/迷因、LINE熱銷/榜
SCAN_QUERY: <脆 / Threads 台灣熱門…>
SCAN_QUERY: <Dcard 或 PTT 熱門…>
SCAN_QUERY: <Google Trends 台灣 / 趨勢 熱搜…>
SCAN_QUERY: <流行語 / 迷因 整理…>
SCAN_QUERY: <LINE 熱銷 / 排行 貼圖…>
SCAN_FINDING: <掃到的當日趨勢 / 候選重點>

## 步驟2 候選評分（≥2 候選並排取最高；七維明細寫進 sources.md）
CANDIDATE: <候選 A> | 總分 <分>
CANDIDATE: <候選 B> | 總分 <分>

## 步驟3 紅海驗證（每條 URL 配一條具體觀察：需含約略件數的數字 + 有/無特輯；請實際開啟 LINE STORE 頁面記錄所見，勿用工具代替搜尋）
REDOCEAN_SEARCH_URL: <https://store.line.me/search/sticker/zh-Hant?q=關鍵字1>
REDOCEAN_FINDING: <實開搜尋頁所見：約 N 件同類貼圖；有/無 特輯或作者專頁；(可選)前排作品長相…>
REDOCEAN_SEARCH_URL: <https://store.line.me/search/sticker/zh-Hant?q=關鍵字2（同義詞）>
REDOCEAN_FINDING: <實開搜尋頁所見：約 N 件同類貼圖；有/無 特輯或作者專頁；(可選)前排作品長相…>
REDOCEAN_VERDICT: <開放可做 / 紅海→換題>

## 步驟3.5 表現形式
FORMAT: <角色型 / 純文字型 / 無字型 / 圖文型 / 實拍 / 訊息貼圖>
FORMAT_REASON: <為何這形式最適合當日情境>

## 步驟4 風格
STYLE: <藝術風格 或 文字藝術風格>

## 鐵律自檢（§1）
IRON_RULES_OK: <yes：版權原創 / 不過氣 / 非紅海(已搜證) / 網感 / 台灣繁中>
"""

# key -> minimum number of filled (non-placeholder) occurrences required
REQUIRED = {
    "SCAN_QUERY": 5,
    "SCAN_FINDING": 1,
    "CANDIDATE": 2,
    "REDOCEAN_SEARCH_URL": 2,
    "REDOCEAN_VERDICT": 1,
    "FORMAT": 1,
    "FORMAT_REASON": 1,
    "STYLE": 1,
    "IRON_RULES_OK": 1,
}

# Breadth guard: the scan queries must COLLECTIVELY span sources, not be 5
# shallow same-angle queries. A category is "covered" if any of its keywords
# appears anywhere in the scan-query text; >= MIN_SOURCE_CATEGORIES must be hit.
SCAN_SOURCE_CATEGORIES = {
    "脆/Threads": ["脆", "threads"],
    "Dcard/PTT": ["dcard", "ptt"],
    "GoogleTrends/趨勢": ["trends", "趨勢", "熱搜"],
    "聲量/溫度計": ["溫度計", "dailyview", "keypo", "聲量"],
    "流行語/迷因": ["流行語", "迷因", "梗", "哏"],
    "LINE熱銷/榜": ["熱銷", "排行", "熱門"],
}
MIN_SOURCE_CATEGORIES = 4

# Phrases that reveal "I didn't actually open LINE STORE" -- a genuine
# observation of a real search-results page never needs to say these, so
# hitting any of them is treated as a confession, not a false positive.
REDOCEAN_PROXY_PHRASES = ["proxy", "代替", "未實開", "建議複驗", "建議直開", "websearch"]


def _proxy_phrase_hit(text: str) -> str | None:
    """Return the first banned proxy/placeholder phrase found in text, or None."""
    lowered = text.lower()
    for phrase in REDOCEAN_PROXY_PHRASES:
        if phrase.lower() in lowered:
            return phrase
    return None


def _has_concrete_signal(text: str) -> bool:
    """A real observation names an approx item count (a digit) and states
    whether a themed collection (特輯) exists -- both are things you can only
    write after actually looking at the search-results page."""
    return bool(re.search(r"\d", text)) and "特輯" in text


def parse_keys(text: str) -> dict[str, list[str]]:
    keys: dict[str, list[str]] = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Z_]+):\s*(.*)$", line.strip())
        if match:
            keys.setdefault(match.group(1), []).append(match.group(2).strip())
    return keys


def filled(values: list[str]) -> list[str]:
    """A value counts only if it is non-empty and has no <...> placeholder."""
    return [v for v in values if v and "<" not in v and ">" not in v]


def cmd_start(slug: str, run_date: str) -> int:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", slug).strip("-") or "brief"
    folder = ROOT / "outputs" / "briefs" / f"{run_date.replace('-', '')}_{slug}"
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / "run-log.md"
    if log.exists():
        print(f"[warn] run-log already exists: {log}")
    else:
        reldir = folder.relative_to(ROOT).as_posix()
        log.write_text(RUN_LOG_TEMPLATE.format(slug=slug, date=run_date, reldir=reldir), encoding="utf-8")
        print(f"[ok] created {log}")
    print("Next: do the scans + LINE STORE red-ocean search, paste evidence into run-log.md,")
    print(f"      write the {len(BRIEF_FILES)} brief files ({', '.join(BRIEF_FILES)}), then: python -m automation.new_brief --finalize {folder.relative_to(ROOT).as_posix()}")
    return 0


def cmd_finalize(folder: Path) -> int:
    folder = folder.resolve()
    problems: list[str] = []

    log = folder / "run-log.md"
    if not log.exists():
        print(f"[FAIL] no run-log.md in {folder} — run --start first.")
        return 1

    keys = parse_keys(log.read_text(encoding="utf-8"))
    for key, need in REQUIRED.items():
        have = len(filled(keys.get(key, [])))
        if have < need:
            problems.append(f"{key}: need {need} filled, have {have} (empty or still a <placeholder>)")

    line_urls = [u for u in filled(keys.get("REDOCEAN_SEARCH_URL", [])) if "store.line.me" in u]
    if len(line_urls) < 2:
        problems.append(f"REDOCEAN_SEARCH_URL: need >=2 store.line.me searches (multi-keyword red-ocean check), have {len(line_urls)}")

    redocean_findings = filled(keys.get("REDOCEAN_FINDING", []))
    proxy_hits = [(f, _proxy_phrase_hit(f)) for f in redocean_findings if _proxy_phrase_hit(f)]
    if proxy_hits:
        text, phrase = proxy_hits[0]
        snippet = text[:40] + ("…" if len(text) > 40 else "")
        problems.append(
            "REDOCEAN_FINDING: contains proxy/placeholder wording "
            f"('{phrase}' in \"{snippet}\") — this describes skipping the search, not doing it. "
            "請實際開啟 LINE STORE 搜尋頁,把看到的件數/特輯有無/前排作品記下來,不要描述『用什麼工具代替搜尋』。"
        )

    concrete_findings = [f for f in redocean_findings if not _proxy_phrase_hit(f) and _has_concrete_signal(f)]
    need_findings = max(len(line_urls), 2)
    if len(concrete_findings) < need_findings:
        missing = need_findings - len(concrete_findings)
        problems.append(
            f"REDOCEAN_FINDING: need >={need_findings} concrete observations (one per REDOCEAN_SEARCH_URL, "
            f"each stating an approx item-count number + 有/無特輯), have {len(concrete_findings)} — "
            f"還缺 {missing} 條:請針對每條 REDOCEAN_SEARCH_URL 實際開啟 LINE STORE 搜尋頁,寫下約幾件同類貼圖、"
            "有沒有看到特輯或作者專頁。"
        )

    scan_text = " ".join(filled(keys.get("SCAN_QUERY", []))).lower()
    covered = [n for n, kws in SCAN_SOURCE_CATEGORIES.items() if any(k.lower() in scan_text for k in kws)]
    if len(covered) < MIN_SOURCE_CATEGORIES:
        missing = [n for n in SCAN_SOURCE_CATEGORIES if n not in covered]
        problems.append(f"scan breadth: covered {len(covered)}/{MIN_SOURCE_CATEGORIES} source categories; still need e.g. {missing[:3]}")

    for name in BRIEF_FILES:
        if not (folder / name).exists():
            problems.append(f"missing file: {name}")

    if problems:
        print(f"[FAIL] brief not finalized — {len(problems)} problem(s):")
        for p in problems:
            print(f"   - {p}")
        return 1

    cand = len(filled(keys.get("CANDIDATE", [])))
    print(f"[PASS] SOP evidence complete: {cand} candidates scored, red-ocean checked, all {len(BRIEF_FILES)} files present.")
    print(f"       {folder.relative_to(ROOT).as_posix() if folder.is_relative_to(ROOT) else folder}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Scaffold + hard-gate a sticker brief's SOP execution.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--start", metavar="SLUG", help="Create a new brief folder + run-log template.")
    group.add_argument("--finalize", metavar="DIR", type=Path, help="Validate a brief's run-log evidence + files.")
    parser.add_argument("--date", default=date.today().isoformat(), help="Run date YYYY-MM-DD (for --start).")
    args = parser.parse_args()

    if args.start:
        return cmd_start(args.start, args.date)
    return cmd_finalize(args.finalize)


if __name__ == "__main__":
    raise SystemExit(main())
