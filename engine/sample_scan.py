"""Sample the inner 50% of each active HCT patch from a scan."""

from __future__ import annotations

import numpy as np
from PIL import Image

from geometry import (
    SampledPatch,
    apply_homography,
    corners_to_homography,
    inner_sample_box,
    patch_rect_cht,
)
from hct_parser import HctReference


def load_rgb_image(path: str) -> np.ndarray:
    """Load scanner RGB as float 0–1, preserving 16-bit when present.

    Pillow silently truncates 16-bit RGB TIFFs to 8-bit, so Howtek/SilverFast
    16-bit scans are read with tifffile first.
    """
    try:
        import tifffile

        array = tifffile.imread(path)
        if array.ndim == 2:
            array = np.stack([array, array, array], axis=-1)
        if array.ndim == 3 and array.shape[0] in (3, 4) and array.shape[-1] not in (3, 4):
            array = np.moveaxis(array, 0, -1)
        if array.shape[-1] > 3:
            array = array[..., :3]
        if array.dtype == np.uint8:
            return array.astype(np.float64) / 255.0
        if array.dtype == np.uint16:
            return array.astype(np.float64) / 65535.0
        maxv = float(np.nanmax(array)) if array.size else 1.0
        scale = 65535.0 if maxv > 1.5 else 1.0
        return np.clip(array.astype(np.float64) / scale, 0, 1)
    except Exception:
        pass

    image = Image.open(path)
    image.load()
    if image.mode not in ("RGB", "I;16", "I;16B", "RGB;16"):
        image = image.convert("RGB")
    array = np.asarray(image)
    if array.ndim == 2:
        array = np.stack([array, array, array], axis=-1)
    if array.shape[-1] > 3:
        array = array[..., :3]
    if array.dtype == np.uint8:
        return array.astype(np.float64) / 255.0
    if array.dtype == np.uint16:
        return array.astype(np.float64) / 65535.0
    if np.issubdtype(array.dtype, np.floating):
        maxv = float(np.nanmax(array)) if array.size else 1.0
        scale = 65535.0 if maxv > 1.5 else 1.0
        return np.clip(array.astype(np.float64) / scale, 0, 1)
    info = np.iinfo(array.dtype)
    return array.astype(np.float64) / float(info.max)


def sample_patches(
    image: np.ndarray,
    ref: HctReference,
    image_corners: list[tuple[float, float]],
    inner_fraction: float = 0.5,
) -> list[SampledPatch]:
    height, width = image.shape[:2]
    h = corners_to_homography(image_corners)
    sampled: list[SampledPatch] = []
    for patch in ref.patches:
        origin, size = patch_rect_cht(patch.row, patch.column)
        inner_origin, inner_size = inner_sample_box(origin, size, inner_fraction)
        # Sample a small grid in cht space, map to image, average.
        steps = 7
        xs = np.linspace(inner_origin[0] + inner_size[0] * 0.08, inner_origin[0] + inner_size[0] * 0.92, steps)
        ys = np.linspace(inner_origin[1] + inner_size[1] * 0.08, inner_origin[1] + inner_size[1] * 0.92, steps)
        grid = np.array([(x, y) for y in ys for x in xs], dtype=np.float64)
        mapped = apply_homography(h, grid)
        pixels = []
        for x, y in mapped:
            if x < 1 or y < 1 or x >= width - 2 or y >= height - 2:
                continue
            ix, iy = int(round(x)), int(round(y))
            pixels.append(image[iy, ix])
        if len(pixels) < 6:
            raise ValueError(
                f"Patch {patch.sample_id} fell outside the scan. Reposition the four crop marks on the HCT corner ticks."
            )
        stack = np.asarray(pixels)
        mean = stack.mean(axis=0)
        std = float(stack.std())
        clipped = bool(
            (float(mean.min()) <= 0.002 and patch.lab[0] > 8.0)
            or float(mean.max()) >= 0.998
        )
        center = apply_homography(h, (origin + size / 2).reshape(1, 2))[0]
        sampled.append(
            SampledPatch(
                sample_id=patch.sample_id,
                rgb=(float(mean[0]), float(mean[1]), float(mean[2])),
                xyz=patch.xyz,
                lab=patch.lab,
                center_xy=(float(center[0]), float(center[1])),
                stddev=std,
                clipped=clipped,
            )
        )
    return sampled


def quality_report(sampled: list[SampledPatch]) -> dict:
    clipped = [p.sample_id for p in sampled if p.clipped]
    rgb = np.array([p.rgb for p in sampled])
    neighbor_flat = 0
    by_id = {p.sample_id: p for p in sampled}
    for patch in sampled:
        row, col = patch.sample_id[0], int(patch.sample_id[1:])
        for dc, dr_letter in ((1, row), (-1, row)):
            nid = f"{dr_letter}{col + dc:02d}"
            other = by_id.get(nid)
            if other is None:
                continue
            if np.linalg.norm(np.array(patch.rgb) - np.array(other.rgb)) < 0.004:
                neighbor_flat += 1
    return {
        "patchCount": len(sampled),
        "clippedCount": len(clipped),
        "clippedIds": clipped[:24],
        "meanStddev": float(np.mean([p.stddev for p in sampled])),
        "nearDuplicateNeighbors": neighbor_flat,
        "rgbMin": rgb.min(axis=0).tolist(),
        "rgbMax": rgb.max(axis=0).tolist(),
        "warnings": _warnings(clipped, neighbor_flat, rgb),
    }


def _warnings(clipped: list[str], neighbor_flat: int, rgb: np.ndarray) -> list[str]:
    warnings = []
    if clipped:
        warnings.append(
            f"{len(clipped)} patch(es) are clipped at 0 or 255. Rescan without auto-exposure and keep endpoints inside the scanner’s range."
        )
    if neighbor_flat > 12:
        warnings.append(
            "Many neighboring patches have nearly identical RGB. Check focus, crop-mark placement, and that the scan is not heavily processed."
        )
    if rgb.max() < 0.55:
        warnings.append("The scan is quite dark. Confirm analog gain / brightness is set for a raw, uncorrected HCT capture.")
    if rgb.min() > 0.08:
        warnings.append("Shadow patches never go very dark. Dmin/Dmax of the scan may be compressed.")
    return warnings
