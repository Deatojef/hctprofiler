"""Evaluate RGB samples through an ICC input profile with Argyll xicclu."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from color import delta_e76
from geometry import SampledPatch
from profile_build import find_xicclu
import subprocess


def parse_xicclu_lab(stdout: str) -> list[tuple[float, float, float]]:
    labs: list[tuple[float, float, float]] = []
    for raw in stdout.splitlines():
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        lower = stripped.lower()
        if lower.startswith("profile") or lower.startswith("lookup"):
            continue
        arrow = stripped.rsplit("->", 1)
        payload = arrow[-1]
        payload = payload.replace("[Lab]", "").replace("[lab]", "")
        nums = []
        for token in payload.replace(",", " ").split():
            try:
                nums.append(float(token))
            except ValueError:
                continue
        if len(nums) >= 3:
            labs.append((nums[0], nums[1], nums[2]))
    return labs


def rgb_to_lab_icc(icc_path: str | Path, rgb: list[tuple[float, float, float]]) -> list[tuple[float, float, float]]:
    """Forward-transform device RGB (0–1) through an input profile to Lab (D50)."""
    tool = find_xicclu()
    lines = "\n".join(f"{r * 100:.6f} {g * 100:.6f} {b * 100:.6f}" for r, g, b in rgb) + "\n"
    # -ff forward (device→PCS), -ia absolute colorimetric so Lab matches spectro
    # XYZ in the HCT file (profcheck uses the same intent). -pl Lab, -s 100 device scale.
    result = subprocess.run(
        [str(tool), "-ff", "-ia", "-pl", "-s", "100", str(icc_path)],
        input=lines,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"xicclu failed for {icc_path}:\n{result.stderr or result.stdout}")
    labs = parse_xicclu_lab(result.stdout)
    if len(labs) != len(rgb):
        raise RuntimeError(
            f"xicclu returned {len(labs)} Lab values for {len(rgb)} RGB samples.\n{result.stdout[-2000:]}"
        )
    return labs


def summarize_delta_e(pairs: list[tuple[tuple[float, float, float], tuple[float, float, float]]]) -> dict:
    errors = np.array([delta_e76(a, b) for a, b in pairs], dtype=np.float64)
    return {
        "peakDeltaE": float(errors.max()) if errors.size else None,
        "avgDeltaE": float(errors.mean()) if errors.size else None,
        "rmsDeltaE": float(np.sqrt(np.mean(errors**2))) if errors.size else None,
        "patchCount": int(errors.size),
    }


def compare_to_baseline(
    sampled: list[SampledPatch],
    new_icc: str | Path,
    baseline_icc: str | Path,
) -> dict:
    """Compare a newly built profile to a legacy ICC on the same sampled RGB."""
    rgb = [p.rgb for p in sampled]
    ref_lab = [p.lab for p in sampled]
    new_lab = rgb_to_lab_icc(new_icc, rgb)
    base_lab = rgb_to_lab_icc(baseline_icc, rgb)
    return {
        "baselinePath": str(baseline_icc),
        "newVsReference": summarize_delta_e(list(zip(new_lab, ref_lab))),
        "baselineVsReference": summarize_delta_e(list(zip(base_lab, ref_lab))),
        "newVsBaseline": summarize_delta_e(list(zip(new_lab, base_lab))),
    }
