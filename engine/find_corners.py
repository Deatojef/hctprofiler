"""Locate HCT crop corners from the diagonal arrows (or plus-shaped ticks).

HutchColor’s crop points are the outer corners of the 22×29 patch grid — the
vertices of the small L-brackets in each corner. Newer targets add cyan
diagonal arrows that point at those vertices. The white 3×3 squares in the
border are registration patches, not crop marks; on 4596 the lower-right
white square sits at row U, two rows above the real BR crop tick.
"""

from __future__ import annotations

import numpy as np
from scipy import ndimage


def find_crop_corners(image: np.ndarray) -> list[tuple[float, float]]:
    """Return TL, TR, BR, BL pixel coordinates of the HCT crop ticks."""
    arrows = _cyan_arrow_corners(image)
    if arrows is not None:
        return arrows
    plus = _plus_mark_corners(image)
    if plus is not None:
        return plus
    raise RuntimeError(
        "Could not find the four HCT corner crop marks (diagonal arrows or plus ticks). "
        "Mark them by hand: the arrow tips / L-bracket vertices at the outer corners of the patch grid."
    )


def _cyan_arrow_corners(image: np.ndarray) -> list[tuple[float, float]] | None:
    rgb = image[..., :3]
    height, width = rgb.shape[:2]
    red, green, blue = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    luma = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    cyan = (blue - red > 0.10) & (blue > 0.18) & (green > red * 0.75) & (luma < 0.48)
    mask = ndimage.binary_dilation(cyan, structure=np.ones((5, 5)))
    mask[:8, :] = False
    mask[-8:, :] = False
    mask[:, :8] = False
    mask[:, -8:] = False

    specs = (
        ((0.0, 0.0), slice(0, int(height * 0.28)), slice(0, int(width * 0.24)), (1, 1)),
        ((width - 1.0, 0.0), slice(0, int(height * 0.28)), slice(int(width * 0.76), width), (-1, 1)),
        ((width - 1.0, height - 1.0), slice(int(height * 0.72), height), slice(int(width * 0.76), width), (-1, -1)),
        ((0.0, height - 1.0), slice(int(height * 0.72), height), slice(0, int(width * 0.24)), (1, -1)),
    )
    corners: list[tuple[float, float]] = []
    for image_corner, y_slice, x_slice, inward in specs:
        labeled, count = ndimage.label(mask[y_slice, x_slice])
        candidates: list[tuple[float, np.ndarray, np.ndarray]] = []
        for idx in range(1, count + 1):
            ys, xs = np.where(labeled == idx)
            area = int(len(xs))
            box_w = int(xs.max() - xs.min() + 1)
            box_h = int(ys.max() - ys.min() + 1)
            if area < 50 or area > 900 or min(box_w, box_h) < 10:
                continue
            if max(box_w, box_h) / min(box_w, box_h) > 2.6:
                continue
            abs_x = x_slice.start + xs.astype(np.float64)
            abs_y = y_slice.start + ys.astype(np.float64)
            cx, cy = float(abs_x.mean()), float(abs_y.mean())
            inset = min(cx, cy, width - 1 - cx, height - 1 - cy)
            if inset < 28:
                continue
            dist = (cx - image_corner[0]) ** 2 + (cy - image_corner[1]) ** 2
            candidates.append((dist, abs_x, abs_y))
        if not candidates:
            return None
        _, abs_x, abs_y = min(candidates, key=lambda item: item[0])
        tip_i = int(np.argmax(inward[0] * abs_x + inward[1] * abs_y))
        tip = (float(abs_x[tip_i]), float(abs_y[tip_i]))
        corners.append(_refine_l_vertex(luma, tip, inward) or tip)
    return corners


def _refine_l_vertex(
    luma: np.ndarray,
    tip: tuple[float, float],
    inward: tuple[int, int],
    steps: int = 16,
) -> tuple[float, float] | None:
    """Walk a few pixels from the arrow tip onto the L-bracket vertex."""
    height, width = luma.shape
    best: tuple[float, float, float] | None = None
    for step in range(steps + 1):
        x = int(round(tip[0] + inward[0] * step))
        y = int(round(tip[1] + inward[1] * step))
        if not (10 <= x < width - 10 and 10 <= y < height - 10):
            continue
        horizontal = sum(1 for t in range(2, 18) if luma[y, x + inward[0] * t] > 0.18)
        vertical = sum(1 for t in range(2, 18) if luma[y + inward[1] * t, x] > 0.18)
        if horizontal < 7 or vertical < 7:
            continue
        score = float(horizontal * vertical + (8 if luma[y, x] > 0.22 else 0))
        if best is None or score > best[0]:
            best = (score, float(x), float(y))
    if best is None:
        return None
    return (best[1], best[2])


def _plus_mark_corners(image: np.ndarray) -> list[tuple[float, float]] | None:
    """Synthetic / older charts draw a white plus at each crop point."""
    rgb = image[..., :3]
    height, width = rgb.shape[:2]
    luma = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    bright = luma > 0.70
    pad = 12
    specs = (
        ((0.0, 0.0), slice(0, int(height * 0.22)), slice(0, int(width * 0.22))),
        ((width - 1.0, 0.0), slice(0, int(height * 0.22)), slice(int(width * 0.78), width)),
        ((width - 1.0, height - 1.0), slice(int(height * 0.78), height), slice(int(width * 0.78), width)),
        ((0.0, height - 1.0), slice(int(height * 0.78), height), slice(0, int(width * 0.22))),
    )
    corners: list[tuple[float, float]] = []
    for image_corner, y_slice, x_slice in specs:
        ys, xs = np.where(bright[y_slice, x_slice])
        best: tuple[float, float, float] | None = None
        for y_off, x_off in zip(ys, xs):
            x = int(x_slice.start + x_off)
            y = int(y_slice.start + y_off)
            if y < pad or x < pad or y >= height - pad or x >= width - pad:
                continue
            horizontal = int(bright[y, x - pad : x + pad + 1].sum())
            vertical = int(bright[y - pad : y + pad + 1, x].sum())
            if horizontal < 12 or vertical < 12:
                continue
            dist = (x - image_corner[0]) ** 2 + (y - image_corner[1]) ** 2
            if best is None or dist < best[0]:
                best = (dist, float(x), float(y))
        if best is None:
            return None
        corners.append((best[1], best[2]))
    return corners
