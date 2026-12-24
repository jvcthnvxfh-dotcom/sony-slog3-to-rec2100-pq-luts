# Sony S-Log3 to Rec.2100 PQ (HDR10) Technical 3D LUTs

**English** | [简体中文](README.md)

A mathematically verified, reproducible suite of **Sony S-Log3 → ITU-R BT.2100 PQ (SMPTE ST 2084 / BT.2020)** technical 3D `.cube` LUTs and Python generator/verifier tools, anchored to **ITU-R BT.2408**.

> **Important Note (Industry Best Practice):** If your NLE supports native 32-bit floating-point wide-gamut color management (**DaVinci Resolve RCM / CST**, **Premiere Pro 25.2+**, **Final Cut Pro**), always prefer native analytical color management over a 3D LUT—especially for Log-to-PQ conversion.
>
> This repository is built for workflows where native S-Log3 → Rec.2100 PQ management is unavailable:
> - **Adobe Premiere Pro 2022–2024 (v22–v24)**
> - **CapCut / Jianying / OBS / FFmpeg (`lut3d`)**
> - **External HDR Monitors & Recorders** (Atomos, SmallHD, Portkeys — dedicated `33×33×33` versions included)

---

## Highlights

- **Exact Sony S-Log3 Full Range (0–1023) EOTF**: `0% black = 95/1023`, `18% gray = 420/1023`.
- **Both Sony Wide Gamuts**: `S-Gamut3` (PP9) and `S-Gamut3.Cine` (PP8), exact D65 matrices to `BT.2020`.
- **ACES-RGC-Inspired C1-Smooth Gamut Compression**: leaves the inner ~90% of BT.2020 (all natural colors, skin tones, Rec.709) completely untouched while smoothly mapping out-of-gamut colors into `[0, 1)` with **zero negative-channel hard clipping**.
- **ITU-R BT.2100 / BT.2408 Luminance-Based OOTF (γ = 1.20)**: `100% Diffuse White = 203 nits`, `18% Middle Gray = 25.9 nits` (no per-channel saturation distortion).
- **Exact-Luminance, Exact-Hue, C1-Smooth Highlight Roll-off (Path-to-White)**: simultaneously applies a C1 rational knee to both luminance `Y` and `max(RGB)`, then blends smoothly toward peak white so `Y_out = rolloff(Y)` and linear hue are preserved with zero C0 kinks or channel inversions.
- **100% Reproducible & Verified**: includes `generate_luts.py` and `verify_luts.py` (automated round-trip verification over all reloaded `.cube` files).

---

## Included LUTs

### 1. Post-Production / NLE (`65×65×65`)
- `luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65.cube` — **Recommended** for S-Gamut3 (PP9), 1000 nits mastering (knee 350 nits)
- `luts/65x65x65/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_65.cube` — **Recommended** for S-Gamut3.Cine (PP8), 1000 nits mastering (knee 350 nits)
- `luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_2000nits_65.cube` — S-Gamut3, 2000 nits mastering (knee 700 nits)
- `luts/65x65x65/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_2000nits_65.cube` — S-Gamut3.Cine, 2000 nits mastering (knee 700 nits)

### 2. Camera / External HDR Monitors (`33×33×33`, LF line endings)
- `luts/33x33x33/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_33.cube`
- `luts/33x33x33/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_33.cube`
- `luts/33x33x33/Sony_SLog3_SGamut3_to_Rec2100_PQ_2000nits_33.cube`
- `luts/33x33x33/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_2000nits_33.cube`

### 3. Premiere Pro 22–24 `Color Space Override → Rec.2100 PQ` Dedicated Fix
- `luts/premiere_v22_v24_override_fix/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65_Pr22OverrideFix.cube`
- `luts/premiere_v22_v24_override_fix/Sony_SLog3_SGamut3Cine_to_Rec2100_PQ_1000nits_65_Pr22OverrideFix.cube`

See [`luts/premiere_v22_v24_override_fix/README.md`](luts/premiere_v22_v24_override_fix/README.md). **Do NOT use these in Resolve, Premiere 25.2+, CapCut, or FFmpeg.**

---

## Best Practices & Usage

1. **Always place the conversion LUT at the END of your grading chain** (e.g., on a top Adjustment Layer in Premiere Pro, or the final node). Perform exposure, white balance, and highlight recovery **before** the LUT while the footage is still in S-Log3.
2. **Premiere Pro 22–24 checklist**:
   - Sequence Working Color Space: `Rec. 2100 PQ`, Graphics White: `203 nits`, enable **Maximum Bit Depth**, LUT Interpolation: **Tetrahedral**.
   - Interpret Footage → Color Space Override: `Rec. 2100 PQ`.
   - Export: **HEVC (H.265)** `Main10` (10-bit), **Render at Maximum Depth**, **Rec. 2020**, **High Dynamic Range (PQ)**, **Include HDR10 Metadata** (`1000 / 0.0001 nits`, `MaxCLL = 1000`, `MaxFALL = 200–400`). Switch to Software Encoding if hardware encoding strips HDR10 metadata.
3. **FFmpeg example**:
```bash
ffmpeg -i input_slog3.mp4 \
  -vf "lut3d=file='luts/65x65x65/Sony_SLog3_SGamut3_to_Rec2100_PQ_1000nits_65.cube':interp=tetrahedral" \
  -c:v libx265 -pix_fmt yuv420p10le -crf 18 \
  -color_primaries bt2020 -color_trc smpte2084 -colorspace bt2020nc \
  -x265-params "hdr-opt=1:repeat-headers=1:colorprim=bt2020:transfer=smpte2084:colormatrix=bt2020nc:master-display=G(8500,39850)B(6550,2300)R(35400,14600)WP(15635,16450)L(10000000,1):max-cll=1000,300" \
  -c:a copy output_pq_hdr10.mp4
```

## Known Physical Limitation of Pure 3D `.cube` LUTs for PQ

To preserve compatibility with Premiere Pro and hardware monitors, `DOMAIN_MIN` is kept at standard `0.0 0.0 0.0`. Because S-Log3 puts 0% black at `95/1023` while PQ is extremely steep near `0–0.15 nits`, a uniform 65³ 3D LUT has an inherent tetrahedral interpolation error of roughly `-10 / +13.8` 10-bit PQ code values in deep near-black shadows (`code 95–108`). For mission-critical theatrical OLED dark-room mastering, use native 32-bit float color management (DaVinci Resolve / Premiere Pro 25.2+).

## Regenerate & Verify

```bash
pip install -r requirements.txt
python generate_luts.py
python verify_luts.py
```

Custom single LUT example:
```bash
python generate_luts.py --custom --gamut SGamut3Cine --size 65 --peak 1500 --knee 500
```

## License

[MIT License](LICENSE)
