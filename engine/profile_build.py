"""Write an Argyll .ti3 file and build an ICC input profile with colprof."""

from __future__ import annotations

import os
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

from geometry import SampledPatch
from hct_parser import HctReference

ROOT = Path(__file__).resolve().parents[1]
ARGYLL_BIN = ROOT / "vendor" / "Argyll_V3.3.0" / "bin"


def argyll_bin_dir() -> Path | None:
    env = os.environ.get("ARGYLL_BIN")
    candidates = []
    if env:
        candidates.append(Path(env))
    candidates.append(ARGYLL_BIN)
    which = shutil.which("colprof")
    if which:
        candidates.append(Path(which).parent)
    for directory in candidates:
        colprof = directory / "colprof"
        if colprof.is_file() and os.access(colprof, os.X_OK):
            return directory
    return None


def find_colprof() -> Path:
    directory = argyll_bin_dir()
    if directory is None:
        raise FileNotFoundError(
            "Argyll CMS colprof was not found. Run scripts/download-argyll.sh or install Argyll and put it on PATH."
        )
    return directory / "colprof"


def find_xicclu() -> Path:
    directory = argyll_bin_dir()
    if directory is None:
        raise FileNotFoundError(
            "Argyll CMS xicclu was not found. Run scripts/download-argyll.sh or install Argyll and put it on PATH."
        )
    for name in ("xicclu", "icclu"):
        path = directory / name
        if path.is_file() and os.access(path, os.X_OK):
            return path
    which = shutil.which("xicclu") or shutil.which("icclu")
    if which:
        return Path(which)
    raise FileNotFoundError("Argyll CMS xicclu/icclu was not found next to colprof.")


def write_ti3(
    sampled: list[SampledPatch],
    ref: HctReference,
    dest: Path,
    description: str,
) -> None:
    created = datetime.now(timezone.utc).strftime("%a %b %d %H:%M:%S UTC %Y")
    lines = [
        "CTI3",
        "",
        f'DESCRIPTOR "{description}"',
        'ORIGINATOR "HCT Profiler"',
        f'CREATED "{created}"',
        'KEYWORD "DEVICE_CLASS"',
        'DEVICE_CLASS "INPUT"',
        'KEYWORD "COLOR_REP"',
        'COLOR_REP "XYZ_RGB"',
        'KEYWORD "ILLUMINANT_NAME"',
        'ILLUMINANT_NAME "D50"',
        "",
        "NUMBER_OF_FIELDS 10",
        "BEGIN_DATA_FORMAT",
        "SAMPLE_ID RGB_R RGB_G RGB_B XYZ_X XYZ_Y XYZ_Z LAB_L LAB_A LAB_B",
        "END_DATA_FORMAT",
        f"NUMBER_OF_SETS {len(sampled)}",
        "BEGIN_DATA",
    ]
    for patch in sampled:
        r, g, b = (c * 100.0 for c in patch.rgb)
        x, y, z = patch.xyz
        L, a, bstar = patch.lab
        lines.append(
            f"{patch.sample_id} {r:.4f} {g:.4f} {b:.4f} {x:.4f} {y:.4f} {z:.4f} {L:.4f} {a:.4f} {bstar:.4f}"
        )
    lines.append("END_DATA")
    lines.append("")
    dest.write_text("\n".join(lines), encoding="utf-8")


def build_icc(
    sampled: list[SampledPatch],
    ref: HctReference,
    workdir: Path,
    description: str | None = None,
    manufacturer: str = "HCT Profiler",
    model: str = "Photo scanner",
) -> dict:
    workdir.mkdir(parents=True, exist_ok=True)
    serial = ref.serial or "HCT"
    desc = description or f"HCT {serial} scanner profile"
    base = workdir / "hct_scan"
    ti3 = Path(str(base) + ".ti3")
    write_ti3(sampled, ref, ti3, desc)
    colprof = find_colprof()
    cmd = [
        str(colprof),
        "-v",
        "-A",
        manufacturer,
        "-M",
        model,
        "-D",
        desc,
        "-C",
        "Created by HCT Profiler from a HutchColor HCT target",
        "-qm",
        "-al",
        str(base),
    ]
    result = subprocess.run(
        cmd,
        cwd=str(workdir),
        capture_output=True,
        text=True,
        check=False,
    )
    log = (result.stdout or "") + ("\n" + result.stderr if result.stderr else "")
    icc = Path(str(base) + ".icc")
    if result.returncode != 0 or not icc.is_file():
        raise RuntimeError(f"colprof failed:\n{log}")

    profcheck_log = None
    profcheck = colprof.parent / "profcheck"
    if profcheck.is_file():
        check = subprocess.run(
            [str(profcheck), "-v", str(ti3), str(icc)],
            capture_output=True,
            text=True,
            check=False,
        )
        profcheck_log = (check.stdout or "") + ("\n" + check.stderr if check.stderr else "")

    fit = _parse_profcheck((profcheck_log or "") + "\n" + log)
    return {
        "iccPath": str(icc),
        "ti3Path": str(ti3),
        "colprofLog": compact_log(log),
        "profcheckLog": compact_log(profcheck_log or ""),
        "fit": fit,
        "description": desc,
        "serial": serial,
    }


def _parse_profcheck(text: str) -> dict:
    peak = avg = rms = None
    for line in text.splitlines():
        lower = line.lower()
        if "peak err" in lower or "max." in lower or "profile check complete" in lower:
            parts = line.replace("=", " ").replace(",", " ").replace(";", " ").split()
            nums = []
            for token in parts:
                try:
                    nums.append(float(token))
                except ValueError:
                    continue
            if len(nums) >= 2:
                peak, avg = nums[0], nums[1]
                if len(nums) >= 3:
                    rms = nums[2]
            elif len(nums) == 1:
                peak = nums[0]
    return {"peakDeltaE": peak, "avgDeltaE": avg, "rmsDeltaE": rms}


def compact_log(text: str) -> str:
    kept = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.endswith("%") and stripped[:-1].replace(".", "").isdigit():
            continue
        if set(stripped) <= {"*"}:
            continue
        kept.append(line)
    return "\n".join(kept[-80:])

