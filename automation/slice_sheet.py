"""Headless slicer: a green-screen sticker SHEET -> LINE-ready sliced PNGs + ZIP.

Pipeline (matches the manual web tool's quality goals):

1. Chroma key — background colour is auto-detected from the border, then keep/
   drop uses BOTH colour distance and connectivity: key-colour pixels connected
   to the border are cut (feathered, anti-aliased); enclosed EXACT-flat leaks
   (key colour in character/text counters) are cut; enclosed SHADED art of any
   hue is kept.
2. Despill — un-multiply removes key-colour spill from soft edges, any bg hue.
3. Content detection — connected components on the foreground (real bounding
   boxes), not a blind fixed grid, so nothing is clipped.
4. Merge — components are binned into the known cols x rows grid by centroid;
   components in the same cell are merged into one sticker. This is what kicks
   in when detection finds MORE pieces than the target (e.g. a title split from
   its character): same-cell pieces fuse back into one. Neighboring components
   are excluded by label, so there is no bleed from the next sticker.

Output (up to the manual upload step):
    line-upload/01.png .. NN.png + main.png + tab.png
    line-sticker-upload.zip
    contact-sheet.png
    qa-report.json
    metadata.json   (from a sibling metadata.md if present)

NOTE: keep/drop uses connectivity + colour, so a colourful subject (red/yellow/
blue/green at once) is handled on a normal screen. The one unsolvable case is
art painted in the EXACT flat key colour while fully enclosed -- give it an
outline/shading, or key on a colour the art avoids.

Reuses image / QA / packaging helpers from automation.daily_pipeline.
"""
from __future__ import annotations

import argparse
import re
from collections import deque
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter

from automation.daily_pipeline import (
    LineSpec,
    contain_on_canvas,
    create_contact_sheet,
    create_zip,
    line_spec_from_config,
    load_config,
    make_accessory,
    optimize_png,
    qa_line_set,
    write_json,
)

ROOT = Path(__file__).resolve().parents[1]


def detect_bg_color(rgb: Image.Image) -> tuple[int, int, int]:
    """Median colour of the border pixels = the chroma-key background.

    Median is robust to a sticker that happens to touch the sheet edge. Lets the
    slicer key ANY screen colour (green / magenta / blue) with no hard-coded
    assumption, so a character that contains green can sit on a non-green screen.
    """
    w, h = rgb.size
    px = rgb.load()
    samples: list[tuple[int, int, int]] = []
    for x in range(0, w, max(1, w // 120)):
        samples.append(px[x, 0])
        samples.append(px[x, h - 1])
    for y in range(0, h, max(1, h // 120)):
        samples.append(px[0, y])
        samples.append(px[w - 1, y])
    mid = len(samples) // 2
    return tuple(sorted(s[k] for s in samples)[mid] for k in range(3))  # type: ignore[return-value]


def compute_alpha(rgb: Image.Image, bg: tuple[int, int, int], lo: float, hi: float) -> bytearray:
    """Smart keep/drop using BOTH colour distance and connectivity.

    A pixel is background if it is the key colour AND (connected to the sheet
    border) OR (an exact-flat match enclosed inside the subject, e.g. green that
    leaked into the counters of a character or the gaps of the art). Subject art
    in any colour -- including the key hue -- is kept as long as it is shaded /
    distinct enough from the exact flat key colour. Outer edges are feathered;
    enclosed decisions are hard (no halo inside the art).

    Fundamental limit: art painted in the EXACT flat key colour while fully
    enclosed is pixel-identical to a leak and gets dropped. Give such elements an
    outline/shading, or key on a colour the art avoids.
    """
    w, h = rgb.size
    br, bgc, bb = bg
    n = w * h
    dist = [0.0] * n
    bg_like = bytearray(n)
    for i, (r, g, b) in enumerate(rgb.getdata()):
        d = ((r - br) ** 2 + (g - bgc) ** 2 + (b - bb) ** 2) ** 0.5
        dist[i] = d
        if d < hi:
            bg_like[i] = 1

    reached = bytearray(n)
    dq: deque[int] = deque()

    def seed(i: int) -> None:
        if bg_like[i] and not reached[i]:
            reached[i] = 1
            dq.append(i)

    for x in range(w):
        seed(x)
        seed((h - 1) * w + x)
    for y in range(h):
        seed(y * w)
        seed(y * w + (w - 1))
    while dq:
        i = dq.popleft()
        x = i % w
        y = i // w
        if x > 0: seed(i - 1)
        if x < w - 1: seed(i + 1)
        if y > 0: seed(i - w)
        if y < h - 1: seed(i + w)

    span = max(1.0, hi - lo)
    alpha = bytearray(n)
    for i in range(n):
        d = dist[i]
        if reached[i]:                       # outer background (connected) -> feathered cut
            alpha[i] = 0 if d <= lo else (255 if d >= hi else int((d - lo) / span * 255))
        elif d < lo:                         # enclosed EXACT key colour -> a leak (counters/gaps)
            alpha[i] = 0
        else:                                # subject, incl enclosed shaded art of any hue
            alpha[i] = 255
    return alpha


def label_components(fg: bytearray, w: int, h: int) -> tuple[list[int], dict[int, dict[str, Any]]]:
    """4-connected component labelling over a binary foreground mask."""
    labels = [0] * (w * h)
    comps: dict[int, dict[str, Any]] = {}
    cur = 0
    for start in range(w * h):
        if not fg[start] or labels[start]:
            continue
        cur += 1
        labels[start] = cur
        dq = deque([start])
        area = 0
        sx = sy = 0
        minx = maxx = start % w
        miny = maxy = start // w
        while dq:
            i = dq.popleft()
            x = i % w
            y = i // w
            area += 1
            sx += x
            sy += y
            if x < minx: minx = x
            if x > maxx: maxx = x
            if y < miny: miny = y
            if y > maxy: maxy = y
            if x > 0 and fg[i - 1] and not labels[i - 1]:
                labels[i - 1] = cur; dq.append(i - 1)
            if x < w - 1 and fg[i + 1] and not labels[i + 1]:
                labels[i + 1] = cur; dq.append(i + 1)
            if y > 0 and fg[i - w] and not labels[i - w]:
                labels[i - w] = cur; dq.append(i - w)
            if y < h - 1 and fg[i + w] and not labels[i + w]:
                labels[i + w] = cur; dq.append(i + w)
        comps[cur] = {"area": area, "bbox": (minx, miny, maxx, maxy), "cx": sx / area, "cy": sy / area}
    return labels, comps


def render_sticker(rgb: Image.Image, labels: list[int], alpha: bytearray, comp_ids: set[int], bbox: tuple[int, int, int, int], bg: tuple[int, int, int]) -> Image.Image:
    """Build one transparent sticker from the given components, despilled.

    Edge pixels are a blend of subject + background; un-multiply recovers the
    true subject colour (`subject = (px - (1-a)*bg) / a`), removing key-colour
    fringe for ANY background colour.
    """
    w = rgb.width
    minx, miny, maxx, maxy = bbox
    cw, ch = maxx - minx + 1, maxy - miny + 1
    px = rgb.load()
    out = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
    out_px = out.load()
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            i = y * w + x
            a = alpha[i]
            if labels[i] in comp_ids and a > 0:
                r, g, b = px[x, y]
                if a < 255:             # un-multiply background spill on soft edges
                    f = a / 255.0
                    r = min(255, max(0, int((r - (1 - f) * bg[0]) / f)))
                    g = min(255, max(0, int((g - (1 - f) * bg[1]) / f)))
                    b = min(255, max(0, int((b - (1 - f) * bg[2]) / f)))
                # green-screen fringe: pale green-tinted edge pixels -> desaturate,
                # but keep SATURATED green art (LED has a low min(r,b)).
                if bg[1] > bg[0] and bg[1] > bg[2]:
                    m = r if r > b else b
                    if g > m and (r if r < b else b) > 125:
                        g = m
                out_px[x - minx, y - miny] = (r, g, b, a)
    return out


def parse_metadata_md(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    blocks = re.findall(r"```\s*\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S)
    if not blocks:
        return None
    tags_raw = blocks[2].strip() if len(blocks) > 2 else ""
    return {
        "title": blocks[0].strip() if blocks else "",
        "description": blocks[1].strip() if len(blocks) > 1 else "",
        "tags": [t.strip() for t in re.split(r"[,，、]", tags_raw) if t.strip()],
    }


def slice_sheet(sheet_path: Path, cols: int, rows: int, out_dir: Path, spec: LineSpec, key_color: tuple[int, int, int] | None, key_lo: float, key_hi: float, min_area: int) -> dict[str, Any]:
    rgb = Image.open(sheet_path).convert("RGB")
    w, h = rgb.size
    target = cols * rows

    bg = key_color or detect_bg_color(rgb)
    print(f"[1/4] chroma key ({w}x{h}) bg={bg}")
    alpha = compute_alpha(rgb, bg, key_lo, key_hi)
    fg = bytearray(1 if a > 128 else 0 for a in alpha)

    print("[2/4] detect components")
    labels, comps = label_components(fg, w, h)
    kept = {cid: info for cid, info in comps.items() if info["area"] >= min_area}

    print(f"[3/4] merge into {cols}x{rows} grid (detected {len(kept)} pieces, target {target})")
    cells: dict[int, list[int]] = {}
    for cid, info in kept.items():
        col = min(cols - 1, max(0, int(info["cx"] * cols / w)))
        row = min(rows - 1, max(0, int(info["cy"] * rows / h)))
        cells.setdefault(row * cols + col, []).append(cid)
    merged = sum(1 for ids in cells.values() if len(ids) > 1)
    empty = [k for k in range(target) if k not in cells]
    if len(kept) > target:
        print(f"      detected > target -> merge engaged: {merged} cell(s) fused multiple pieces")
    if empty:
        print(f"      WARNING empty cells (possible touching/under-detect): {[e + 1 for e in empty]}")

    print("[4/4] cut + clean + resize")
    line_dir = out_dir / "line-upload"
    line_dir.mkdir(parents=True, exist_ok=True)
    first: Image.Image | None = None
    for k in range(target):
        comp_ids = set(cells.get(k, []))
        if not comp_ids:
            blank = Image.new("RGBA", (spec.sticker_width, spec.sticker_height), (0, 0, 0, 0))
            optimize_png(blank, line_dir / f"{k + 1:02d}.png")
            continue
        bxs = [comps[c]["bbox"] for c in comp_ids]
        bbox = (min(b[0] for b in bxs), min(b[1] for b in bxs), max(b[2] for b in bxs), max(b[3] for b in bxs))
        raw = render_sticker(rgb, labels, alpha, comp_ids, bbox, bg)
        a_ch = raw.getchannel("A").filter(ImageFilter.MinFilter(3))   # choke 1px: remove the green AA rim
        raw.putalpha(a_ch.filter(ImageFilter.GaussianBlur(0.6)))      # then soften
        sticker = contain_on_canvas(raw, spec.sticker_width, spec.sticker_height, padding=12)
        optimize_png(sticker, line_dir / f"{k + 1:02d}.png")
        if first is None:
            first = raw

    if first is not None:
        optimize_png(make_accessory(first, spec.main_width, spec.main_height), line_dir / "main.png")
        optimize_png(make_accessory(first, spec.tab_width, spec.tab_height), line_dir / "tab.png")

    qa = qa_line_set(line_dir, target, spec)
    write_json(out_dir / "qa-report.json", qa)
    create_contact_sheet(line_dir, target, out_dir / "contact-sheet.png")
    line_zip = out_dir / "line-sticker-upload.zip"
    create_zip(line_dir, line_zip)

    meta = parse_metadata_md(out_dir / "metadata.md") or {}
    write_json(out_dir / "metadata.json", {
        "title": meta.get("title", ""),
        "description": meta.get("description", ""),
        "tags": meta.get("tags", []),
        "sticker_count": target,
        "detected_pieces": len(kept),
        "merged_cells": merged,
        "empty_cells": [e + 1 for e in empty],
        "source_sheet": sheet_path.name,
        "line_spec": spec.__dict__,
        "review_required": True,
    })
    return {"qa": qa, "line_zip": str(line_zip), "detected": len(kept), "merged": merged, "empty": empty}


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Slice a green-screen sticker sheet into a LINE upload set.")
    p.add_argument("--sheet", type=Path, required=True)
    p.add_argument("--cols", type=int, default=6)
    p.add_argument("--rows", type=int, default=4)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--config", type=Path, default=ROOT / "automation" / "config.json")
    p.add_argument("--key-color", default="auto", help="background colour 'r,g,b', or 'auto' to detect from the border.")
    p.add_argument("--key-lo", type=float, default=70, help="colour distance: <= this is exact background (enclosed leak cutoff).")
    p.add_argument("--key-hi", type=float, default=200, help="colour distance: outer-edge feather end / flood reach.")
    p.add_argument("--min-area", type=int, default=80, help="drop components smaller than this (noise).")
    return p.parse_args()


def main() -> int:
    args = parse_args()
    sheet_path = args.sheet.resolve()
    if not sheet_path.exists():
        raise SystemExit(f"Sheet not found: {sheet_path}")
    out_dir = (args.out or sheet_path.parent).resolve()
    config = load_config(args.config)
    spec = line_spec_from_config(config)
    key_color = None if args.key_color == "auto" else tuple(int(c) for c in args.key_color.split(","))
    result = slice_sheet(sheet_path, args.cols, args.rows, out_dir, spec, key_color, args.key_lo, args.key_hi, args.min_area)
    qa = result["qa"]
    print(f"[done] QA={qa['status']} issues={len(qa['issues'])} detected={result['detected']} merged_cells={result['merged']} empty={[e + 1 for e in result['empty']]}")
    print(f"[done] ZIP: {result['line_zip']}")
    for issue in qa["issues"]:
        print(f"   [{issue['severity']}] {issue['message']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
