# Sample files

- `4596.txt` — HutchColor reference for Fuji Velvia 4×5 transmission HCT serial 4596 (public data from hutchcolor.com). Use only with that physical target.
- `demo-hct.tif` — Synthetic chart rendered from 4596 so the app can be tried without a scanner. It is not a device characterization.

Rebuild:

```bash
python3 engine/hct_profile.py demo --ref samples/4596.txt --out samples/demo-hct.tif
```
