# Howtek Colormax HCT 4596

Real drum-scanner captures of HutchColor HCT serial **4596** (Fuji Velvia / RVP, 4×5 transmission), plus the ICC profiles built from those scans with the previous (now unavailable) Mac software.

| Scan | Date | Depth | Software | Legacy ICC |
| --- | --- | --- | --- | --- |
| `scans/Hutchcolor073210.tif` | 2010-07-31 | 8-bit | SilverFast 6.6.2r2 | `icc/Hutchcolor073210_1225.icc` |
| `scans/HCT_Target_07082015.tif` | 2015-07-08 | 16-bit | SilverFast 6.6.2r5 | `icc/HCT_Target_07082015_200500.icc` |
| `scans/HCT-08132016.tif` | 2016-08-13 | 16-bit | SilverFast 6.6.2r5 | `icc/HCT-08132016_1800.icc` |

All three TIFFs are tagged **HOWTEK Colormax D 5404**, 300 ppi. The 2016 16-bit scan is the one to prefer for new profiles.

`4596.txt` is the numbered HutchColor reference that must match this target.

`scans.json` stores image size and crop-mark corners at the cyan diagonal arrows / L-bracket vertices (the outer corners of the 22×29 patch grid). The white 3×3 squares in the border are registration patches, not crop marks — on this target the lower-right white square sits at row U, two rows above the real BR tick. The white squares at A15 / L29 / V29 also do not match the spectro values for those cells (those cells are near-black in the reference), so a fully automatic grid still needs a human check.

The legacy ICC files are Apple CMM, ICC v2.1 **Input / RGB→Lab** profiles (relative colorimetric). Use them as a ΔE baseline, not a byte-for-byte target.
