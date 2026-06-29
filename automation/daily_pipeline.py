from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import time
import zipfile
from dataclasses import dataclass
from datetime import date, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

import requests
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = ROOT / "automation" / "config.example.json"
ALLOWED_LINE_COUNTS = {8, 16, 24, 32, 40}
DEFAULT_MESSAGES = [
    "早安",
    "收到",
    "OK",
    "謝謝",
    "加油",
    "晚安",
    "等等",
    "笑死",
    "抱歉",
    "出發",
    "完成",
    "好耶",
    "辛苦",
    "在嗎",
    "太棒",
    "不要",
    "可以",
    "先忙",
    "快來",
    "掰掰",
    "讚啦",
    "已讀",
    "救命",
    "衝",
]


@dataclass(frozen=True)
class LineSpec:
    sticker_width: int = 370
    sticker_height: int = 320
    main_width: int = 240
    main_height: int = 240
    tab_width: int = 96
    tab_height: int = 74
    max_png_bytes: int = 1024 * 1024


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def slugify(value: str, fallback: str = "sticker-set") -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower()).strip("-")
    return slug or fallback


def load_config(path: Path | None) -> dict[str, Any]:
    config = read_json(DEFAULT_CONFIG_PATH)
    if path and path.exists():
        user_config = read_json(path)
        config = deep_merge(config, user_config)
    elif path:
        print(f"[warn] Config not found: {path}. Using defaults from {DEFAULT_CONFIG_PATH}.")
    return config


def deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def line_spec_from_config(config: dict[str, Any]) -> LineSpec:
    payload = config.get("line", {})
    return LineSpec(
        sticker_width=int(payload.get("sticker_width", 370)),
        sticker_height=int(payload.get("sticker_height", 320)),
        main_width=int(payload.get("main_width", 240)),
        main_height=int(payload.get("main_height", 240)),
        tab_width=int(payload.get("tab_width", 96)),
        tab_height=int(payload.get("tab_height", 74)),
        max_png_bytes=int(payload.get("max_png_bytes", 1024 * 1024)),
    )


def topic_key(theme: dict[str, Any]) -> str:
    raw = theme.get("memory_key") or theme.get("slug") or f"{theme.get('title', '')}-{theme.get('subject', '')}"
    raw_text = str(raw).strip()
    slug = slugify(raw_text, fallback="")
    if slug:
        return slug
    digest = hashlib.sha1(raw_text.encode("utf-8")).hexdigest()[:12]
    return f"topic-{digest}"


def resolve_memory_path(config: dict[str, Any], output_root: Path) -> Path:
    theme_memory = config.get("theme_memory", {})
    raw_path = theme_memory.get("path", "theme-memory.json")
    path = Path(raw_path)
    if path.is_absolute():
        return path
    return output_root / path


def load_theme_memory(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schema_version": 1, "entries": []}
    payload = read_json(path)
    payload.setdefault("schema_version", 1)
    payload.setdefault("entries", [])
    return payload


def save_theme_memory(path: Path, payload: dict[str, Any]) -> None:
    payload["updated_at"] = datetime.now().isoformat(timespec="seconds")
    write_json(path, payload)


def used_topic_keys(memory: dict[str, Any], include_mock: bool = False) -> set[str]:
    keys: set[str] = set()
    for entry in memory.get("entries", []):
        if entry.get("mock") and not include_mock:
            continue
        key = entry.get("topic_key")
        if key:
            keys.add(str(key))
    return keys


def theme_candidates(config: dict[str, Any]) -> list[dict[str, Any]]:
    raw_themes = list(config.get("theme_rotation") or []) + list(config.get("topic_ideas") or [])
    seen: set[str] = set()
    candidates: list[dict[str, Any]] = []
    for raw in raw_themes:
        theme = dict(raw)
        key = topic_key(theme)
        if key in seen:
            continue
        seen.add(key)
        theme["memory_key"] = key
        theme.setdefault("slug", key)
        candidates.append(theme)
    return candidates


def pick_themes(config: dict[str, Any], count: int, run_date: date, used_keys: set[str] | None = None) -> list[dict[str, Any]]:
    themes = theme_candidates(config)
    if not themes:
        raise ValueError("theme_rotation or topic_ideas must contain at least one theme.")
    rng = random.Random(f"{run_date.isoformat()}:{count}:{len(themes)}")
    ordered = list(themes)
    rng.shuffle(ordered)
    used_keys = used_keys or set()
    eligible = [theme for theme in ordered if topic_key(theme) not in used_keys]
    if len(eligible) < count:
        missing = count - len(eligible)
        raise ValueError(
            f"Not enough unused themes. Need {missing} more theme(s). "
            "Add entries to automation/config.json topic_ideas, or run with --ignore-theme-memory."
        )
    return eligible[:count]


def take_messages(config: dict[str, Any], theme: dict[str, Any], count: int) -> list[str]:
    messages = list(theme.get("messages") or config.get("default_messages") or DEFAULT_MESSAGES)
    if not messages:
        raise ValueError(f"Theme {theme.get('slug', '<unknown>')} has no messages.")
    while len(messages) < count:
        messages.extend(messages)
    return messages[:count]


def build_prompt(config: dict[str, Any], theme: dict[str, Any], message: str, index: int, count: int) -> str:
    style = config.get("style", {})
    return "\n".join(
        [
            "Create one premium static LINE sticker as a transparent PNG.",
            f"Sticker {index:02d}/{count:02d}.",
            f"Theme: {theme.get('title', theme.get('slug', 'LINE stickers'))}.",
            f"Subject: {theme.get('subject', 'original cute mascot')}.",
            f"Text on sticker: {message}",
            f"Character direction: {style.get('character_direction', '')}",
            f"Visual style: {style.get('visual_style', '')}",
            f"Background rule: {style.get('background', 'transparent background only')}",
            f"Text rule: {style.get('text_direction', '')}",
            "Composition: centered single sticker object, thick readable outline, clear emotion, no crop, no tiny details.",
            "Safety: no copyrighted characters, no brand logos, no celebrities, no watermark, no QR code, no offensive or adult content.",
        ]
    )


def openai_client() -> Any:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("The openai package is not installed. Run: python -m pip install -r requirements.txt") from exc
    return OpenAI()


def generate_openai_image(client: Any, config: dict[str, Any], prompt: str) -> Image.Image:
    kwargs: dict[str, Any] = {
        "model": config.get("image_model", "gpt-image-1"),
        "prompt": prompt,
        "size": config.get("image_size", "1024x1024"),
    }
    image_quality = config.get("image_quality")
    if image_quality:
        kwargs["quality"] = image_quality

    result = client.images.generate(**kwargs)
    item = result.data[0]
    b64 = getattr(item, "b64_json", None)
    if b64:
        return Image.open(BytesIO(base64.b64decode(b64))).convert("RGBA")

    url = getattr(item, "url", None)
    if url:
        response = requests.get(url, timeout=120)
        response.raise_for_status()
        return Image.open(BytesIO(response.content)).convert("RGBA")

    raise RuntimeError("OpenAI image response did not include b64_json or url.")


def font_path() -> str | None:
    candidates = [
        r"C:\Windows\Fonts\msjh.ttc",
        r"C:\Windows\Fonts\mingliu.ttc",
        r"C:\Windows\Fonts\arial.ttf",
    ]
    for candidate in candidates:
        if Path(candidate).exists():
            return candidate
    return None


def load_font(size: int) -> ImageFont.ImageFont:
    path = font_path()
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def make_mock_image(theme: dict[str, Any], message: str, index: int) -> Image.Image:
    image = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    hue = (index * 41) % 360
    fill = hsl_to_rgb(hue, 0.78, 0.62)
    accent = hsl_to_rgb((hue + 120) % 360, 0.72, 0.48)
    shadow = (0, 0, 0, 44)
    body = [220, 250, 804, 810]
    draw.ellipse([body[0] + 22, body[1] + 26, body[2] + 22, body[3] + 26], fill=shadow)
    draw.ellipse(body, fill=fill + (255,), outline=(34, 34, 34, 255), width=18)
    draw.ellipse([365, 430, 430, 505], fill=(28, 30, 32, 255))
    draw.ellipse([594, 430, 659, 505], fill=(28, 30, 32, 255))
    draw.arc([390, 530, 635, 690], 15, 165, fill=(28, 30, 32, 255), width=18)
    draw.rounded_rectangle([292, 134, 732, 286], radius=42, fill=(255, 255, 255, 246), outline=accent + (255,), width=12)

    font = load_font(72 if len(message) <= 3 else 58)
    bbox = draw.textbbox((0, 0), message, font=font, stroke_width=5)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text(
        ((1024 - tw) / 2, 172 - th / 2),
        message,
        fill=(24, 26, 28, 255),
        font=font,
        stroke_width=5,
        stroke_fill=(255, 255, 255, 255),
    )
    return image


def hsl_to_rgb(h: int, s: float, l: float) -> tuple[int, int, int]:
    c = (1 - abs(2 * l - 1)) * s
    x = c * (1 - abs((h / 60) % 2 - 1))
    m = l - c / 2
    if h < 60:
        r, g, b = c, x, 0
    elif h < 120:
        r, g, b = x, c, 0
    elif h < 180:
        r, g, b = 0, c, x
    elif h < 240:
        r, g, b = 0, x, c
    elif h < 300:
        r, g, b = x, 0, c
    else:
        r, g, b = c, 0, x
    return (round((r + m) * 255), round((g + m) * 255), round((b + m) * 255))


def strip_background(image: Image.Image) -> Image.Image:
    rgba = image.convert("RGBA")
    alpha = rgba.getchannel("A")
    extrema = alpha.getextrema()
    if extrema[0] < 12:
        return rgba

    rgb = rgba.convert("RGB")
    w, h = rgb.size
    sample_points = [
        (0, 0),
        (w - 1, 0),
        (0, h - 1),
        (w - 1, h - 1),
        (w // 2, 0),
        (w // 2, h - 1),
    ]
    colors = [rgb.getpixel(point) for point in sample_points]
    bg = tuple(round(sum(channel) / len(colors)) for channel in zip(*colors))
    tolerance = 46
    new_alpha = Image.new("L", rgb.size, 255)
    pixels = rgb.load()
    alpha_pixels = new_alpha.load()
    for y in range(h):
        for x in range(w):
            r, g, b = pixels[x, y]
            dist = ((r - bg[0]) ** 2 + (g - bg[1]) ** 2 + (b - bg[2]) ** 2) ** 0.5
            green_screen = g > 165 and g > r * 1.25 and g > b * 1.25
            if dist < tolerance or green_screen:
                alpha_pixels[x, y] = 0
            elif dist < tolerance + 24:
                alpha_pixels[x, y] = round((dist - tolerance) / 24 * 255)
    rgba.putalpha(new_alpha)
    return rgba


def alpha_bbox(image: Image.Image) -> tuple[int, int, int, int] | None:
    alpha = image.getchannel("A")
    return alpha.getbbox()


def trim_to_alpha(image: Image.Image, margin: int = 12) -> Image.Image:
    bbox = alpha_bbox(image)
    if not bbox:
        return image
    left = max(0, bbox[0] - margin)
    top = max(0, bbox[1] - margin)
    right = min(image.width, bbox[2] + margin)
    bottom = min(image.height, bbox[3] + margin)
    return image.crop((left, top, right, bottom))


def contain_on_canvas(image: Image.Image, width: int, height: int, padding: int = 10) -> Image.Image:
    image = trim_to_alpha(image.convert("RGBA"), margin=8)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    available_w = max(1, width - padding * 2)
    available_h = max(1, height - padding * 2)
    scale = min(available_w / image.width, available_h / image.height)
    next_size = (max(1, round(image.width * scale)), max(1, round(image.height * scale)))
    resized = image.resize(next_size, Image.Resampling.LANCZOS)
    x = (width - resized.width) // 2
    y = (height - resized.height) // 2
    canvas.alpha_composite(resized, (x, y))
    return canvas


def make_accessory(image: Image.Image, width: int, height: int) -> Image.Image:
    return contain_on_canvas(image, width, height, padding=2)


def optimize_png(image: Image.Image, path: Path) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path, format="PNG", optimize=True, compress_level=9)
    return path.stat().st_size


def png_size(image: Image.Image) -> int:
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True, compress_level=9)
    return len(buffer.getvalue())


def image_alpha_stats(image: Image.Image) -> dict[str, Any]:
    alpha = image.getchannel("A")
    histogram = alpha.histogram()
    transparent = sum(histogram[:16])
    opaque = sum(histogram[240:])
    total = image.width * image.height
    bbox = alpha.getbbox()
    return {
        "transparent_ratio": round(transparent / total, 4),
        "opaque_ratio": round(opaque / total, 4),
        "alpha_bbox": list(bbox) if bbox else None,
    }


def average_hash(image: Image.Image) -> str:
    small = image.convert("L").resize((8, 8), Image.Resampling.LANCZOS)
    values = list(small.tobytes())
    avg = sum(values) / len(values)
    bits = "".join("1" if value > avg else "0" for value in values)
    return f"{int(bits, 2):016x}"


def content_hash(image: Image.Image) -> str:
    normalized = image.convert("RGBA")
    digest = hashlib.sha256()
    digest.update(f"{normalized.width}x{normalized.height}:RGBA".encode("ascii"))
    digest.update(normalized.tobytes())
    return digest.hexdigest()


def qa_line_set(line_dir: Path, count: int, spec: LineSpec) -> dict[str, Any]:
    issues: list[dict[str, str]] = []
    items: list[dict[str, Any]] = []
    if count not in ALLOWED_LINE_COUNTS:
        issues.append({"severity": "error", "message": f"Sticker count {count} is not valid for LINE static stickers."})

    required = ["main.png", "tab.png"] + [f"{index:02d}.png" for index in range(1, count + 1)]
    for name in required:
        if not (line_dir / name).exists():
            issues.append({"severity": "error", "message": f"Missing {name}."})

    for index in range(1, count + 1):
        path = line_dir / f"{index:02d}.png"
        if not path.exists():
            continue
        image = Image.open(path).convert("RGBA")
        stats = image_alpha_stats(image)
        item = {
            "file": path.name,
            "width": image.width,
            "height": image.height,
            "bytes": path.stat().st_size,
            "average_hash": average_hash(image),
            "content_hash": content_hash(image),
            **stats,
        }
        items.append(item)
        if image.size != (spec.sticker_width, spec.sticker_height):
            issues.append({"severity": "error", "message": f"{path.name} has {image.width}x{image.height}, expected {spec.sticker_width}x{spec.sticker_height}."})
        if item["bytes"] > spec.max_png_bytes:
            issues.append({"severity": "error", "message": f"{path.name} is larger than {spec.max_png_bytes} bytes."})
        if stats["transparent_ratio"] < 0.10:
            issues.append({"severity": "warning", "message": f"{path.name} has little transparency; background removal may have failed."})
        if not stats["alpha_bbox"]:
            issues.append({"severity": "error", "message": f"{path.name} appears blank."})

    seen_hashes: dict[str, str] = {}
    for item in items:
        duplicate = seen_hashes.get(item["content_hash"])
        if duplicate:
            issues.append({"severity": "warning", "message": f"{duplicate} and {item['file']} are exact duplicate output images."})
        else:
            seen_hashes[item["content_hash"]] = item["file"]

    for accessory, expected in {
        "main.png": (spec.main_width, spec.main_height),
        "tab.png": (spec.tab_width, spec.tab_height),
    }.items():
        path = line_dir / accessory
        if path.exists():
            image = Image.open(path)
            if image.size != expected:
                issues.append({"severity": "error", "message": f"{accessory} has {image.width}x{image.height}, expected {expected[0]}x{expected[1]}."})

    status = "pass"
    if any(issue["severity"] == "error" for issue in issues):
        status = "fail"
    elif issues:
        status = "warn"
    return {"status": status, "issues": issues, "items": items}


def fit_text(value: str, limit: int) -> str:
    normalized = re.sub(r"\s+", " ", value).strip()
    if len(normalized) <= limit:
        return normalized
    return normalized[: max(0, limit - 1)].rstrip() + "…"


def build_metadata(theme: dict[str, Any], set_index: int, count: int, creator: dict[str, Any]) -> dict[str, Any]:
    title = fit_text(f"{theme.get('title', 'Daily Chat')} {set_index:02d}", 40)
    description = fit_text(theme.get("description", "Expressive stickers for daily LINE chats."), 160)
    keywords = list(dict.fromkeys(theme.get("keywords", []) + ["LINE", "sticker", "chat"]))
    return {
        "title": title,
        "description": description,
        "tags": keywords[:10],
        "sticker_count": count,
        "creator": creator.get("name", ""),
        "copyright": creator.get("copyright", ""),
        "review_required": True,
    }


def create_contact_sheet(line_dir: Path, count: int, path: Path) -> None:
    cols = min(6, count)
    rows = (count + cols - 1) // cols
    cell_w = 220
    cell_h = 210
    header_h = 40
    sheet = Image.new("RGBA", (cols * cell_w, header_h + rows * cell_h), (250, 250, 247, 255))
    draw = ImageDraw.Draw(sheet)
    draw.text((14, 12), "LINE Sticker Contact Sheet", fill=(24, 26, 28, 255), font=load_font(18))
    for idx in range(count):
        image = Image.open(line_dir / f"{idx + 1:02d}.png").convert("RGBA")
        thumb = contain_on_canvas(image, 170, 150, padding=2)
        col = idx % cols
        row = idx // cols
        x = col * cell_w
        y = header_h + row * cell_h
        draw.rectangle([x + 8, y + 8, x + cell_w - 8, y + cell_h - 8], outline=(220, 224, 220, 255), width=1)
        sheet.alpha_composite(thumb, (x + 25, y + 22))
        draw.text((x + 12, y + 174), f"{idx + 1:02d}.png", fill=(88, 96, 99, 255), font=load_font(16))
    optimize_png(sheet, path)


def create_zip(source_dir: Path, output_zip: Path, include_root: bool = False) -> None:
    output_zip.parent.mkdir(parents=True, exist_ok=True)
    output_zip_resolved = output_zip.resolve()
    with zipfile.ZipFile(output_zip, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(source_dir.rglob("*")):
            if path.is_file() and path.resolve() != output_zip_resolved:
                arcname = path.relative_to(source_dir.parent if include_root else source_dir)
                archive.write(path, arcname.as_posix())


def append_jsonl(path: Path, item: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(item, ensure_ascii=False) + "\n")


def generate_set(
    config: dict[str, Any],
    theme: dict[str, Any],
    run_date: date,
    set_index: int,
    count: int,
    output_root: Path,
    mock: bool,
    client: Any | None,
) -> dict[str, Any]:
    spec = line_spec_from_config(config)
    date_dir = output_root / run_date.isoformat()
    set_slug = f"set-{set_index:02d}-{slugify(theme.get('slug') or theme.get('title') or 'stickers')}"
    set_dir = date_dir / set_slug
    raw_dir = set_dir / "source"
    line_dir = set_dir / "line-upload"
    raw_dir.mkdir(parents=True, exist_ok=True)
    line_dir.mkdir(parents=True, exist_ok=True)

    messages = take_messages(config, theme, count)
    prompts: list[dict[str, Any]] = []
    processed_images: list[Image.Image] = []
    retry_limit = int(config.get("retry_limit", 2))
    sleep_seconds = float(config.get("request_sleep_seconds", 1.0))

    for index, message in enumerate(messages, start=1):
        prompt = build_prompt(config, theme, message, index, count)
        prompts.append({"index": index, "message": message, "prompt": prompt})
        image: Image.Image | None = None
        for attempt in range(1, retry_limit + 2):
            try:
                if mock:
                    image = make_mock_image(theme, message, index)
                else:
                    if client is None:
                        raise RuntimeError("OpenAI client is not initialized.")
                    image = generate_openai_image(client, config, prompt)
                break
            except Exception as exc:
                if attempt > retry_limit:
                    raise
                print(f"[warn] Generation failed for {set_slug}/{index:02d}, retry {attempt}/{retry_limit}: {exc}")
                time.sleep(min(30, 2 ** attempt))
        assert image is not None
        optimize_png(image, raw_dir / f"{index:02d}-source.png")
        line_image = contain_on_canvas(strip_background(image), spec.sticker_width, spec.sticker_height, padding=10)
        optimize_png(line_image, line_dir / f"{index:02d}.png")
        processed_images.append(line_image)
        print(f"[ok] {set_slug} {index:02d}/{count} {message}")
        if not mock and sleep_seconds > 0:
            time.sleep(sleep_seconds)

    main = make_accessory(processed_images[0], spec.main_width, spec.main_height)
    tab = make_accessory(processed_images[0], spec.tab_width, spec.tab_height)
    optimize_png(main, line_dir / "main.png")
    optimize_png(tab, line_dir / "tab.png")

    metadata = build_metadata(theme, set_index, count, config.get("creator", {}))
    qa = qa_line_set(line_dir, count, spec)
    create_contact_sheet(line_dir, count, set_dir / "contact-sheet.png")
    line_zip = set_dir / "line-sticker-upload.zip"
    project_zip = set_dir / "line-sticker-project.zip"
    create_zip(line_dir, line_zip)

    manifest = {
        "app": "LINE Sticker Forge Automation",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "run_date": run_date.isoformat(),
        "set_index": set_index,
        "theme": theme,
        "topic_key": topic_key(theme),
        "line_spec": spec.__dict__,
        "metadata": metadata,
        "qa": qa,
        "line_upload_dir": str(line_dir),
        "line_upload_zip": str(line_zip),
        "project_zip": str(project_zip),
        "mock": mock,
    }
    write_json(set_dir / "prompts.json", prompts)
    write_json(set_dir / "metadata.json", metadata)
    write_json(set_dir / "qa-report.json", qa)
    write_json(set_dir / "manifest.json", manifest)
    create_zip(set_dir, project_zip, include_root=True)
    return manifest


def remember_manifest(memory_path: Path, manifest: dict[str, Any], run_date: date, mock: bool) -> None:
    memory = load_theme_memory(memory_path)
    theme = manifest.get("theme", {})
    key = manifest.get("topic_key") or topic_key(theme)
    entries = memory.setdefault("entries", [])
    entries.append(
        {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "run_date": run_date.isoformat(),
            "topic_key": key,
            "slug": theme.get("slug"),
            "title": theme.get("title"),
            "subject": theme.get("subject"),
            "metadata_title": manifest.get("metadata", {}).get("title"),
            "qa_status": manifest.get("qa", {}).get("status"),
            "manifest": str(Path(manifest["line_upload_dir"]).parent / "manifest.json"),
            "line_upload_zip": manifest.get("line_upload_zip"),
            "mock": mock,
        }
    )
    save_theme_memory(memory_path, memory)


def run_uploader(
    manifest: dict[str, Any],
    submit: bool,
    non_interactive: bool,
    form_timeout_seconds: int,
    keep_open_seconds: int,
) -> int:
    manifest_path = Path(manifest["line_upload_dir"]).parent / "manifest.json"
    args = [
        sys.executable,
        str(ROOT / "automation" / "line_creator_uploader.py"),
        "--manifest",
        str(manifest_path),
    ]
    if submit:
        args.append("--submit")
    if non_interactive:
        args.append("--non-interactive")
    if form_timeout_seconds:
        args.extend(["--form-timeout-seconds", str(form_timeout_seconds)])
    if keep_open_seconds:
        args.extend(["--keep-open-seconds", str(keep_open_seconds)])
    return subprocess.call(args, cwd=str(ROOT))


STATUS_SYMBOLS = {"start": "▶", "done": "✓", "skip": "⏭", "fail": "✗"}


def write_status(output_root: Path, kind: str, message: str) -> None:
    """Append one glanceable line to runs/status.log for unattended runs.

    Mirrors a start/done/skip/fail ledger so an overnight scheduled run can be
    checked at a glance the next morning. Logging must never raise and abort a
    real generation run, so all filesystem errors are swallowed and printed.
    """
    symbol = STATUS_SYMBOLS.get(kind, "-")
    stamp = datetime.now().isoformat(sep=" ", timespec="seconds")
    line = f"[{stamp}] {symbol} {message}"
    try:
        output_root.mkdir(parents=True, exist_ok=True)
        with (output_root / "status.log").open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
    except Exception as exc:  # never let logging break the run
        print(f"[warn] Could not write status log: {exc}")
    print(line)


def production_preflight() -> list[str]:
    """Return blocking problems for a real (non-mock) run. Empty list means OK.

    Fails fast before any image is generated so a scheduled 5 AM slot is not
    silently burned when the key or SDK is not ready.
    """
    problems: list[str] = []
    key = (os.environ.get("OPENAI_API_KEY") or "").strip()
    if not key or re.search(r"replace_with|your_openai_api_key", key, re.IGNORECASE):
        problems.append("OPENAI_API_KEY is missing or still a placeholder in .env.")
    try:
        import openai  # noqa: F401
    except Exception as exc:  # pragma: no cover - environment dependent
        problems.append(f"openai package is not importable: {exc}")
    return problems


def already_completed_today(output_root: Path, run_date: date) -> bool:
    """True if a real (non-mock) run already finished for run_date.

    Guards against same-day duplicate runs, for example a Windows scheduled-task
    catch-up firing in the morning after the slot was already produced.
    """
    summary_path = output_root / run_date.isoformat() / "run-summary.json"
    if not summary_path.exists():
        return False
    try:
        summary = read_json(summary_path)
    except Exception:
        return False
    return bool(summary.get("sets")) and not summary.get("mock", False)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate daily LINE sticker sets and package them for LINE Creators Market.")
    parser.add_argument("--config", type=Path, default=ROOT / "automation" / "config.json", help="Path to automation config JSON.")
    parser.add_argument("--date", default=date.today().isoformat(), help="Run date in YYYY-MM-DD.")
    parser.add_argument("--sets", type=int, default=None, help="Number of sticker sets to generate.")
    parser.add_argument("--count", type=int, default=None, help="Sticker count per set. Must be 8, 16, 24, 32, or 40.")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory.")
    parser.add_argument("--mock", action="store_true", help="Generate local mock stickers without calling OpenAI.")
    parser.add_argument("--upload", action="store_true", help="Open the LINE Creators Market uploader after generation.")
    parser.add_argument("--submit", action="store_true", help="Allow uploader to click the final submit/review button if selectors are configured.")
    parser.add_argument("--upload-non-interactive", action="store_true", help="Run the uploader without keyboard prompts for scheduled tasks.")
    parser.add_argument("--upload-form-timeout-seconds", type=int, default=300, help="Seconds to wait for the LINE upload form in non-interactive mode.")
    parser.add_argument("--upload-keep-open-seconds", type=int, default=0, help="Seconds to keep the browser open after each non-interactive upload attempt.")
    parser.add_argument("--ignore-theme-memory", action="store_true", help="Allow themes that already exist in the theme memory ledger.")
    parser.add_argument("--record-mock-memory", action="store_true", help="Write mock runs to the theme memory ledger. Useful for testing memory behavior.")
    parser.add_argument("--force", action="store_true", help="Run even if a real run already completed for this date. Overrides the same-day idempotency guard.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    run_date = date.fromisoformat(args.date)
    config = load_config(args.config)
    sets_per_day = int(args.sets or config.get("sets_per_day", 3))
    sticker_count = int(args.count or config.get("stickers_per_set", 24))
    if sticker_count not in ALLOWED_LINE_COUNTS:
        raise SystemExit(f"Sticker count must be one of {sorted(ALLOWED_LINE_COUNTS)}.")

    output_root = (args.output_dir or ROOT / str(config.get("output_dir", "runs"))).resolve()
    output_root.mkdir(parents=True, exist_ok=True)
    mock = bool(args.mock)

    write_status(
        output_root,
        "start",
        f"date={run_date.isoformat()} sets={sets_per_day} count={sticker_count} mock={mock}",
    )

    # Same-day idempotency: a catch-up trigger must not re-bill an already
    # produced day. Mock runs are for testing and always proceed.
    if not mock and not args.force and already_completed_today(output_root, run_date):
        write_status(
            output_root,
            "skip",
            f"a real run already completed for {run_date.isoformat()} (use --force to override)",
        )
        return 0

    # Production preflight: fail fast and loudly before generating anything.
    if not mock:
        problems = production_preflight()
        if problems:
            for problem in problems:
                print(f"[error] {problem}")
            write_status(output_root, "fail", "preflight blocked: " + "; ".join(problems))
            return 2

    manifests: list[dict[str, Any]] = []
    try:
        theme_memory_config = config.get("theme_memory", {})
        memory_enabled = bool(theme_memory_config.get("enabled", True)) and not args.ignore_theme_memory
        record_mock_memory = bool(theme_memory_config.get("record_mock_runs", False)) or bool(args.record_mock_memory)
        memory_path = resolve_memory_path(config, output_root)
        memory = load_theme_memory(memory_path) if memory_enabled else {"entries": []}
        used_keys = used_topic_keys(memory, include_mock=record_mock_memory) if memory_enabled else set()
        client = None if mock else openai_client()
        themes = pick_themes(config, sets_per_day, run_date, used_keys)

        for set_index, theme in enumerate(themes, start=1):
            manifest = generate_set(config, theme, run_date, set_index, sticker_count, output_root, mock, client)
            manifests.append(manifest)
            if memory_enabled and (not mock or record_mock_memory):
                remember_manifest(memory_path, manifest, run_date, mock)
            append_jsonl(output_root / "upload-queue.jsonl", {
                "created_at": datetime.now().isoformat(timespec="seconds"),
                "status": "pending_review",
                "manifest": str(Path(manifest["line_upload_dir"]).parent / "manifest.json"),
                "line_upload_zip": manifest["line_upload_zip"],
                "qa_status": manifest["qa"]["status"],
                "title": manifest["metadata"]["title"],
            })

        summary = {
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "run_date": run_date.isoformat(),
            "sets": len(manifests),
            "sticker_count": sticker_count,
            "mock": mock,
            "theme_memory": {
                "enabled": memory_enabled,
                "path": str(memory_path),
                "recorded": bool(memory_enabled and (not mock or record_mock_memory)),
            },
            "manifests": [str(Path(item["line_upload_dir"]).parent / "manifest.json") for item in manifests],
            "qa_statuses": [item["qa"]["status"] for item in manifests],
        }
        write_json(output_root / run_date.isoformat() / "run-summary.json", summary)

        if args.upload or config.get("auto_upload_after_generate"):
            for manifest in manifests:
                if manifest["qa"]["status"] == "fail":
                    print(f"[skip] Upload skipped for {manifest['metadata']['title']} because QA failed.")
                    continue
                result = run_uploader(
                    manifest,
                    submit=args.submit,
                    non_interactive=args.upload_non_interactive,
                    form_timeout_seconds=args.upload_form_timeout_seconds,
                    keep_open_seconds=args.upload_keep_open_seconds,
                )
                if result != 0:
                    print(f"[warn] Uploader exited with code {result} for {manifest['metadata']['title']}.")
    except Exception as exc:
        write_status(output_root, "fail", f"{type(exc).__name__}: {exc}")
        raise

    topics = ",".join(topic_key(item.get("theme", {})) for item in manifests) or "-"
    qa_summary = ",".join(item["qa"]["status"] for item in manifests) or "-"
    write_status(
        output_root,
        "done",
        f"sets={len(manifests)} qa={qa_summary} topics={topics} dir={output_root / run_date.isoformat()}",
    )
    print(f"[done] Generated {len(manifests)} sticker set(s). Summary: {output_root / run_date.isoformat() / 'run-summary.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
