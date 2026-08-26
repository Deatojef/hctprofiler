"""Locate HCT crop-mark corners from the 3×3 white fiducial squares."""

from __future__ import annotations

import numpy as np
from scipy import ndimage


def find_crop_corners(image: np.ndarray) -> list[tuple[float, float]]:
    """Return TL, TR, BR, BL pixel coordinates of the HCT fiducial box."""
    blobs = _white_squares(image)
    # Ignore film-rebate flashes that touch the frame.
    interior = [b for b in blobs if b["x0"] > 12 and b["y0"] > 12]
    if len(interior) >= 4:
        blobs = interior
    if len(blobs) < 4:
        raise RuntimeError("Could not isolate the white HCT fiducial squares. Mark the four crop ticks by hand.")

    xs = np.array([b["cx"] for b in blobs])
    ys = np.array([b["cy"] for b in blobs])
    xmin, xmax = float(xs.min()), float(xs.max())
    ymin, ymax = float(ys.min()), float(ys.max())

    def nearest(tx: float, ty: float) -> dict:
        return min(blobs, key=lambda b: (b["cx"] - tx) ** 2 + (b["cy"] - ty) ** 2)

    tl = nearest(xmin, ymin)
    tr = nearest(xmax, ymin)
    br = nearest(xmax, ymax)
    bl = nearest(xmin, ymax)
    return [
        (tl["x0"], tl["y0"]),
        (tr["x1"], tr["y0"]),
        (br["x1"], br["y1"]),
        (bl["x0"], bl["y1"]),
    ]


def _white_squares(image: np.ndarray) -> list[dict]:
    rgb = image[..., :3]
    luma = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
    chroma = rgb.max(axis=-1) - rgb.min(axis=-1)
    thr = float(np.quantile(luma, 0.985))
    mask = (luma >= max(thr, 0.55)) & (chroma < 0.12)
    mask = ndimage.binary_opening(mask, structure=np.ones((3, 3)))
    labeled, count = ndimage.label(mask)
    blobs: list[dict] = []
    for idx in range(1, count + 1):
        ys, xs = np.where(labeled == idx)
        area = int(len(xs))
        w = int(xs.max() - xs.min() + 1)
        h = int(ys.max() - ys.min() + 1)
        if not (28 <= w <= 60 and 28 <= h <= 60):
            continue
        aspect = max(w, h) / max(1, min(w, h))
        if aspect > 1.35 or area < 900:
            continue
        blobs.append(
            {
                "area": area,
                "cx": float(xs.mean()),
                "cy": float(ys.mean()),
                "x0": float(xs.min()),
                "y0": float(ys.min()),
                "x1": float(xs.max()),
                "y1": float(ys.max()),
            }
        )
    return blobs
