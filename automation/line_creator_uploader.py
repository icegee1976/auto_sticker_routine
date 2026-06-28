from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SELECTORS = ROOT / "automation" / "upload-selectors.example.json"


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def resolve_manifest(args: argparse.Namespace) -> dict[str, Any]:
    if args.manifest:
        return read_json(args.manifest.resolve())
    if args.package:
        package = args.package.resolve()
        return {
            "line_upload_zip": str(package),
            "metadata": {
                "title": args.title or package.parent.name,
                "description": args.description or "",
                "copyright": args.copyright or "",
            },
        }
    raise SystemExit("Provide --manifest or --package.")


def selector_config(path: Path | None) -> dict[str, Any]:
    target = path if path and path.exists() else DEFAULT_SELECTORS
    return read_json(target)


def first_visible(page: Any, candidates: list[str]) -> Any | None:
    for candidate in candidates:
        locator = locator_for(page, candidate)
        try:
            if locator.count() and locator.first.is_visible(timeout=1500):
                return locator.first
        except Exception:
            continue
    return None


def locator_for(page: Any, candidate: str) -> Any:
    if candidate.startswith("label:"):
        return page.get_by_label(candidate.removeprefix("label:").strip())
    if candidate.startswith("text:"):
        return page.get_by_text(candidate.removeprefix("text:").strip())
    return page.locator(candidate)


def fill_optional(page: Any, selectors: list[str], value: str, field_name: str) -> bool:
    if not value:
        return False
    locator = first_visible(page, selectors)
    if not locator:
        print(f"[warn] Could not find {field_name} field. Add a selector in automation/upload-selectors.json.")
        return False
    locator.fill(value)
    print(f"[ok] Filled {field_name}.")
    return True


def upload_package(page: Any, selector: str, package: Path) -> bool:
    locator = page.locator(selector).first
    try:
        locator.set_input_files(str(package))
        print(f"[ok] Uploaded {package}.")
        return True
    except Exception as exc:
        print(f"[warn] Could not attach ZIP with selector {selector!r}: {exc}")
        print("       If LINE exposes separate file inputs, upload manually in the opened browser or update automation/upload-selectors.json.")
        return False


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Assisted LINE Creators Market upload for a generated sticker package.")
    parser.add_argument("--manifest", type=Path, help="Generated manifest.json from a sticker set.")
    parser.add_argument("--package", type=Path, help="line-sticker-upload.zip path.")
    parser.add_argument("--selectors", type=Path, default=ROOT / "automation" / "upload-selectors.json", help="Optional selector override JSON.")
    parser.add_argument("--profile-dir", type=Path, default=ROOT / ".line-creator-profile", help="Persistent browser profile for LINE login.")
    parser.add_argument("--url", help="Override LINE Creators Market URL.")
    parser.add_argument("--title", help="Title override when --package is used.")
    parser.add_argument("--description", help="Description override when --package is used.")
    parser.add_argument("--copyright", help="Copyright override when --package is used.")
    parser.add_argument("--submit", action="store_true", help="Click the configured submit/review button after filling fields.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("Playwright is not installed for Python.")
        print("Run: python -m pip install -r requirements.txt")
        print("Then install browser binaries once: python -m playwright install chromium")
        return 2

    manifest = resolve_manifest(args)
    selectors_payload = selector_config(args.selectors)
    selectors = selectors_payload.get("selectors", {})
    metadata = manifest.get("metadata", {})
    package = Path(manifest.get("line_upload_zip", args.package or "")).resolve()
    if not package.exists():
        raise SystemExit(f"Package not found: {package}")

    url = args.url or selectors_payload.get("new_item_url") or "https://creator.line.me/my/"
    args.profile_dir.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        context = playwright.chromium.launch_persistent_context(
            str(args.profile_dir),
            headless=False,
            viewport={"width": 1366, "height": 900},
        )
        page = context.pages[0] if context.pages else context.new_page()
        page.goto(url, wait_until="domcontentloaded")
        print("[info] Browser opened. Log in to LINE Creators Market if prompted.")
        input("Press Enter after the new sticker/item form is visible...")

        upload_package(page, selectors.get("zip_input", "input[type='file']"), package)
        fill_optional(page, selectors.get("title", []), metadata.get("title", ""), "title")
        fill_optional(page, selectors.get("description", []), metadata.get("description", ""), "description")
        fill_optional(page, selectors.get("copyright", []), metadata.get("copyright", ""), "copyright")

        screenshot = package.parent / "line-creator-upload-page.png"
        page.screenshot(path=str(screenshot), full_page=True)
        print(f"[ok] Screenshot saved to {screenshot}")

        if args.submit:
            submit = first_visible(page, selectors.get("submit", []))
            if not submit:
                print("[warn] Submit selector not found. Leaving browser open for manual review.")
            else:
                submit.click()
                print("[ok] Submit/review button clicked.")
        else:
            print("[info] Submit/review was not clicked. Review the browser page and submit manually when ready.")

        input("Press Enter to close the browser...")
        context.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
