#!/usr/bin/env python3
"""Build an ICC scanner profile from an HCT scan + numbered reference file."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from demo_target import render_demo_scan  # noqa: E402
from geometry import patch_overlay  # noqa: E402
from hct_parser import parse_hct_file  # noqa: E402
from icc_eval import compare_to_baseline  # noqa: E402
from profile_build import build_icc  # noqa: E402
from sample_scan import load_rgb_image, quality_report, sample_patches  # noqa: E402


def parse_corners(text: str) -> list[tuple[float, float]]:
    nums = [float(tok) for tok in text.replace(",", " ").split() if tok]
    if len(nums) != 8:
        raise ValueError("Corners must be 8 numbers: x1 y1 x2 y2 x3 y3 x4 y4 (TL TR BR BL).")
    return [(nums[i], nums[i + 1]) for i in range(0, 8, 2)]


def cmd_demo(args: argparse.Namespace) -> int:
    samples = ROOT.parent / "samples"
    ref = Path(args.ref) if args.ref else samples / "4596.txt"
    out = Path(args.out) if args.out else samples / "demo-hct.tif"
    meta = out.with_suffix(".json")
    render_demo_scan(ref, out, meta)
    print(json.dumps({"tif": str(out), "meta": str(meta)}, indent=2))
    return 0


def cmd_parse(args: argparse.Namespace) -> int:
    ref = parse_hct_file(args.ref)
    print(
        json.dumps(
            {
                "serial": ref.serial,
                "measureDate": ref.measure_date,
                "mediaManufacturer": ref.media_manufacturer,
                "mediaCode": ref.media_code,
                "mediaType": ref.media_type,
                "mediaSize": ref.media_size,
                "rows": ref.rows,
                "columns": ref.columns,
                "patchCount": len(ref.patches),
            }
        )
    )
    return 0


def cmd_profile(args: argparse.Namespace) -> int:
    ref = parse_hct_file(args.ref)
    corners = parse_corners(args.corners)
    image = load_rgb_image(args.scan)
    sampled = sample_patches(image, ref, corners)
    quality = quality_report(sampled)
    overlay = patch_overlay(ref, corners) if args.overlay else None
    workdir = Path(args.workdir) if args.workdir else Path(tempfile.mkdtemp(prefix="hctprof-"))
    built = build_icc(sampled, ref, workdir, description=args.description)
    icc_bytes = Path(built["iccPath"]).read_bytes()
    out_icc = Path(args.out) if args.out else Path(built["iccPath"])
    if args.out:
        Path(args.out).write_bytes(icc_bytes)
    baseline = None
    if args.baseline:
        baseline = compare_to_baseline(sampled, built["iccPath"], args.baseline)
    payload = {
        "ok": True,
        "metadata": {
            "serial": ref.serial,
            "measureDate": ref.measure_date,
            "mediaManufacturer": ref.media_manufacturer,
            "mediaCode": ref.media_code,
            "mediaType": ref.media_type,
            "mediaSize": ref.media_size,
            "patchCount": len(ref.patches),
        },
        "quality": quality,
        "fit": built["fit"],
        "description": built["description"],
        "iccPath": str(out_icc),
        "iccBytes": len(icc_bytes),
        "colprofLog": built["colprofLog"],
        "profcheckLog": built["profcheckLog"],
        "baseline": baseline,
        "overlay": overlay,
        "samples": [
            {
                "id": p.sample_id,
                "rgb": [round(c * 255, 2) for c in p.rgb],
                "lab": list(p.lab),
                "clipped": p.clipped,
            }
            for p in sampled[:12]
        ],
    }
    print(json.dumps(payload))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="HCT scanner profiler")
    sub = parser.add_subparsers(dest="cmd", required=True)

    demo = sub.add_parser("demo", help="Render a synthetic HCT TIFF from a reference file")
    demo.add_argument("--ref")
    demo.add_argument("--out")
    demo.set_defaults(func=cmd_demo)

    parse = sub.add_parser("parse", help="Show HCT reference metadata")
    parse.add_argument("ref")
    parse.set_defaults(func=cmd_parse)

    prof = sub.add_parser("profile", help="Sample a scan and write an ICC profile")
    prof.add_argument("--scan", required=True)
    prof.add_argument("--ref", required=True)
    prof.add_argument("--corners", required=True, help="TL TR BR BL as 8 numbers")
    prof.add_argument("--out")
    prof.add_argument("--workdir")
    prof.add_argument("--description")
    prof.add_argument("--overlay", action="store_true")
    prof.add_argument(
        "--baseline",
        help="Optional legacy ICC to compare against (ΔE vs spectro and vs the new profile)",
    )
    prof.set_defaults(func=cmd_profile)

    args = parser.parse_args()
    try:
        return args.func(args)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
