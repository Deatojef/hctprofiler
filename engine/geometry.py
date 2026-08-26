"""HCT chart geometry from Argyll Hutchcolor.cht fiducials and uniform 22x29 grid."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from hct_parser import ROWS, HctReference

# Fiducial box from Argyll ref/Hutchcolor.cht (TL, TR, BR, BL)
CHT_FIDUCIALS = np.array(
    [
        [99.5, 25.5],
        [815.5, 25.5],
        [816.5, 565.5],
        [99.5, 565.5],
    ],
    dtype=np.float64,
)

# Y 01 29 A V tile_x tile_y origin_x origin_y
PATCH_ORIGIN = np.array([99.5, 25.5], dtype=np.float64)
PATCH_SIZE = np.array([24.689655, 24.545454], dtype=np.float64)
GRID_COLUMNS = 29
GRID_ROWS = 22


@dataclass
class SampledPatch:
    sample_id: str
    rgb: tuple[float, float, float]
    xyz: tuple[float, float, float]
    lab: tuple[float, float, float]
    center_xy: tuple[float, float]
    stddev: float
    clipped: bool


def homography(src: np.ndarray, dst: np.ndarray) -> np.ndarray:
    matrix = []
    for (x, y), (u, v) in zip(src, dst):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y, -u])
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y, -v])
    _, _, vt = np.linalg.svd(np.asarray(matrix, dtype=np.float64))
    h = vt[-1].reshape(3, 3)
    return h / h[2, 2]


def apply_homography(h: np.ndarray, points: np.ndarray) -> np.ndarray:
    pts = np.asarray(points, dtype=np.float64)
    ones = np.ones((pts.shape[0], 1))
    hom = np.concatenate([pts, ones], axis=1)
    mapped = (h @ hom.T).T
    mapped = mapped[:, :2] / mapped[:, 2:3]
    return mapped


def patch_rect_cht(row_letter: str, column: int) -> tuple[np.ndarray, np.ndarray]:
    row_i = ROWS.index(row_letter)
    col_i = column - 1
    top_left = PATCH_ORIGIN + np.array([col_i, row_i], dtype=np.float64) * PATCH_SIZE
    return top_left, PATCH_SIZE


def inner_sample_box(top_left: np.ndarray, size: np.ndarray, shrink: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    """Return inner rectangle using the central `shrink` fraction of the patch (Hutch: ~50%)."""
    margin = (1.0 - shrink) / 2.0
    inner_origin = top_left + size * margin
    inner_size = size * shrink
    return inner_origin, inner_size


def corners_to_homography(image_corners: list[tuple[float, float]]) -> np.ndarray:
    if len(image_corners) != 4:
        raise ValueError("Exactly four crop-mark corners are required (top-left, top-right, bottom-right, bottom-left).")
    dst = np.asarray(image_corners, dtype=np.float64)
    return homography(CHT_FIDUCIALS, dst)


def patch_overlay(ref: HctReference, image_corners: list[tuple[float, float]]) -> list[dict]:
    h = corners_to_homography(image_corners)
    overlay = []
    for patch in ref.patches:
        origin, size = patch_rect_cht(patch.row, patch.column)
        box = np.array(
            [
                origin,
                origin + np.array([size[0], 0]),
                origin + size,
                origin + np.array([0, size[1]]),
            ]
        )
        mapped = apply_homography(h, box)
        center = apply_homography(h, (origin + size / 2).reshape(1, 2))[0]
        overlay.append(
            {
                "id": patch.sample_id,
                "polygon": mapped.tolist(),
                "center": center.tolist(),
            }
        )
    return overlay
