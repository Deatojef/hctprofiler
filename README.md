# HCT Profiler

Build ICC **scanner input profiles** from a [HutchColor HCT](http://www.hutchcolor.com/HCT_overview.htm) target instead of a Kodak IT8.

The HCT is a ~528-patch, individually measured target (22×29 layout, 63-step near-neutral scale). Each physical target has a serial number and a matching reference text file. This app samples the scan, pairs RGB with the reference Lab/XYZ data, and writes an ICC profile with [Argyll CMS](https://www.argyllcms.com/) `colprof`.

This repository is a local web app: drop in a raw HCT TIFF and the numbered reference file, mark the four crop arrows, and download an `.icc`. The usual way to run it is Docker (a laptop, a Mac, or a Raspberry Pi on the LAN).

## Run with Docker

Requirements: Docker with Compose.

```bash
docker compose up --build -d
```

Open [http://127.0.0.1:43147](http://127.0.0.1:43147) (or `http://<pi-hostname>:43147` from another machine). Stop with `docker compose down`.

The image is Linux **amd64** (upstream Argyll 3.3.0) and **arm64** (Raspberry Pi 4/5; distro Argyll). After the first Pi boot, load the Howtek 2016 sample once and confirm ΔE vs the legacy ICC still looks like ~0.6 average.

GitHub Actions publishes `ghcr.io/deatojef/hctprofiler` from `main`. On a Pi you can skip the local build:

```bash
docker compose pull
docker compose up -d
```

(The package may need to be public, or `docker login ghcr.io` with a GitHub token that can read packages.)

## Operator workflow

1. Scan the HCT as **raw RGB TIFF** (no scanner color management, no USM, endpoints not clipped). Upright, text block lower left.
2. Run this app, choose that TIFF and the numbered HCT reference file (must match the sticker on the target).
3. Click the four crop marks: top-left, top-right, bottom-right, bottom-left. On this HCT those are the cyan diagonal arrows pointing at the L-bracket vertices — not the white squares in the border.
4. Build and download the ICC. Assign it in the scanning software for subsequent film scans.

The included **4596** materials are a Fuji Velvia (RVP) 4×5 transmission HCT: the numbered reference file, a synthetic chart for UI practice, and three Howtek Colormax D 5404 drum scans (2010 8-bit, 2015/2016 16-bit) with the ICC profiles previously made from those scans.

## Run locally (without Docker)

Requirements: Python 3.10+, Node 20+, Argyll CMS `colprof`.

```bash
python3 -m pip install -r engine/requirements.txt
./scripts/download-argyll.sh          # Linux x86_64; or install Argyll and put it on PATH
python3 engine/hct_profile.py demo    # optional: rebuild samples/demo-hct.tif
npm install
npm run dev -- --port 43147 --hostname 127.0.0.1
```

Open [http://127.0.0.1:43147](http://127.0.0.1:43147). Use **Synthetic 4596** or a **Howtek** drum scan, then **Build ICC profile**. Howtek samples attach the matching legacy ICC so the result panel can report ΔE against that retired profile.

### CLI

```bash
python3 engine/hct_profile.py parse samples/4596.txt
python3 engine/hct_profile.py profile \
  --scan /path/to/HCT.tif \
  --ref /path/to/4596.txt \
  --corners "x1 y1 x2 y2 x3 y3 x4 y4" \
  --out scanner.icc \
  --baseline samples/howtek-4596/icc/HCT-08132016_1800.icc
```

Corners are image pixels at the HCT crop ticks (arrow / L-bracket vertices), in TL / TR / BR / BL order.

```bash
python3 engine/test_hct.py
```

## Quality notes

- Patch RGB is the mean of the inner 50% of each active cell (Hutch’s guidance).
- `colprof` builds a Lab LUT input profile (`-qm -al`). `profcheck` reports in-sample ΔE.
- Compare new profiles against legacy ICC files from retired software only as a sanity check: different engines, viewing conditions, and LUT sizes will not match byte-for-byte. The app reports ΔE of both profiles versus the spectro reference, and ΔE between the two profiles on the same sampled RGB.
- Out-of-gamut HCT patches encoded as sRGB in the demo scan will clip; a real 16-bit scanner TIFF should not.

## License

Application code is for this project. Argyll CMS is AGPL-3.0 and is **not** vendored in git; the Docker image downloads or apt-installs it separately. HCT reference data remains HutchColor’s. Do not redistribute a purchased target’s measurement file beyond your own use.
