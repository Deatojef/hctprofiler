"""Render a synthetic HCT scan from a reference file so the workflow can be exercised without a scanner."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from color import xyz_d50_to_srgb
from geometry import CHT_FIDUCIALS, PATCH_ORIGIN, PATCH_SIZE, GRID_COLUMNS, GRID_ROWS
from hct_parser import ROWS, parse_hct_file

SCALE = 2.2
MARGIN = 48


def render_demo_scan(ref_path: Path, out_tif: Path, out_meta: Path) -> None:
    ref = parse_hct_file(str(ref_path))
    chart_w = float(PATCH_ORIGIN[0] + GRID_COLUMNS * PATCH_SIZE[0] + 80)
    chart_h = float(PATCH_ORIGIN[1] + GRID_ROWS * PATCH_SIZE[1] + 40)
    width = int(chart_w * SCALE) + MARGIN * 2
    height = int(chart_h * SCALE) + MARGIN * 2
    canvas = np.zeros((height, width, 3), dtype=np.float64)
    canvas[:] = (0.08, 0.08, 0.08)

    by_id = ref.patch_map
    for r, letter in enumerate(ROWS):
        for c in range(GRID_COLUMNS):
            sample_id = f"{letter}{c + 1:02d}"
            origin = PATCH_ORIGIN + np.array([c, r]) * PATCH_SIZE
            x0 = int(MARGIN + origin[0] * SCALE)
            y0 = int(MARGIN + origin[1] * SCALE)
            x1 = int(MARGIN + (origin[0] + PATCH_SIZE[0]) * SCALE)
            y1 = int(MARGIN + (origin[1] + PATCH_SIZE[1]) * SCALE)
            patch = by_id.get(sample_id)
            if patch is None:
                color = (0.12, 0.12, 0.12)
            else:
                color = xyz_d50_to_srgb(patch.xyz)
            canvas[y0:y1, x0:x1] = color

    image = Image.fromarray(np.clip(canvas * 255, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(image)
    try:
        font = ImageFont.load_default()
    except Exception:
        font = None

    fiducials = []
    for x, y in CHT_FIDUCIALS:
        px = MARGIN + x * SCALE
        py = MARGIN + y * SCALE
        fiducials.append((px, py))
        _crop_mark(draw, px, py)

    caption = (
        f"HCT DEMO  {ref.serial or ''}  {ref.media_manufacturer or ''} "
        f"{ref.media_code or ''}  {ref.media_type or ''}  {ref.media_size or ''}"
    )
    draw.rectangle((MARGIN, height - 36, width - MARGIN, height - 12), fill=(20, 20, 20))
    draw.text((MARGIN + 8, height - 34), caption, fill=(220, 220, 210), font=font)

    preview = out_tif.with_suffix(".jpg")
    image.save(preview, format="JPEG", quality=90)
    out_tif.parent.mkdir(parents=True, exist_ok=True)
    image.save(out_tif, format="TIFF", compression="tiff_lzw")
    out_meta.write_text(
        json.dumps(
            {
                "width": width,
                "height": height,
                "corners": fiducials,
                "serial": ref.serial,
                "preview": str(preview),
                "note": "Synthetic HCT rendered from reference XYZ. Use this to learn the workflow; a real uncorrected scanner TIFF is required for a working film-scanner profile.",
            },
            indent=2,
        )
    )


def _crop_mark(draw: ImageDraw.ImageDraw, x: float, y: float, arm: int = 14) -> None:
    draw.line((x - arm, y, x + arm, y), fill=(250, 250, 245), width=2)
    draw.line((x, y - arm, x, y + arm), fill=(250, 250, 245), width=2)
    draw.ellipse((x - 3, y - 3, x + 3, y + 3), outline=(250, 250, 245))
