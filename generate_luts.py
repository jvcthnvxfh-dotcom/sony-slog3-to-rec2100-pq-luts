#!/usr/bin/env python3
"""
Sony S-Log3 (S-Gamut3 / S-Gamut3.Cine) -> ITU-R BT.2100 PQ (BT.2020) Technical 3D LUT Generator.

Pipeline (32/64-bit floating-point analytical color science):
  0. [Optional, Pr 22-24 Override Fix ONLY] Inverse YCbCr matrix (M709_inv @ M2020_fwd)
     to cancel Premiere Pro 22-24 decoding Rec.709-coded Sony MP4s with BT.2020 YCC matrix
     when Color Space Override is set to Rec.2100 PQ (9,16,9).
  1. Official Sony S-Log3 EOTF (Full Range 0-1023 -> linear reflectance; 0% = 95, 18% = 420).
  2. Exact D65 primary conversion matrix: S-Gamut3 or S-Gamut3.Cine -> ITU-R BT.2020.
  3. ACES-RGC-inspired C1-smooth per-channel gamut compression in linear BT.2020:
     leaves inner ~90% of BT.2020 untouched and smoothly maps out-of-gamut colors into [0, 1)
     with zero negative-channel hard clipping.
  4. ITU-R BT.2100 / BT.2408 luminance-based OOTF (gamma = 1.20):
     100% Diffuse White = 203 nits, 18% Middle Gray = 25.9 nits.
  5. Exact-luminance, exact-hue, C1-smooth highlight roll-off & path-to-white desaturation:
     rational knee (350 -> 1000 nits or 700 -> 2000 nits) applied smoothly to both Y and max(RGB),
     blended toward peak white to preserve Y_out = rolloff(Y) and linear hue with zero C0 kinks.
  6. SMPTE ST 2084 (PQ) OETF -> [0.0, 1.0].
"""

import argparse
import os
import numpy as np

# SMPTE ST 2084 (PQ) constants
M1 = 2610.0 / 16384.0
M2 = 2523.0 / 4096.0 * 128.0
C1 = 3424.0 / 4096.0
C2 = 2413.0 / 4096.0 * 32.0
C3 = 2392.0 / 4096.0 * 32.0

# ITU-R BT.2020 / BT.2100 luminance coefficients (Y_2020)
LUMA_2020 = np.array([0.2627, 0.6780, 0.0593], dtype=np.float64)


def rgb_to_xyz_matrix(rx, ry, gx, gy, bx, by, wx, wy):
    """Compute 3x3 linear RGB -> CIE XYZ matrix from chromaticity coordinates."""
    def xy_to_xyz(x, y):
        return np.array([x / y, 1.0, (1.0 - x - y) / y], dtype=np.float64)

    M = np.column_stack([xy_to_xyz(rx, ry), xy_to_xyz(gx, gy), xy_to_xyz(bx, by)])
    S = np.linalg.solve(M, xy_to_xyz(wx, wy))
    return M * S[None, :]


def ycbcr_matrices(Kr, Kb):
    """Return (RGB->YCbCr, YCbCr->RGB) matrices for given Kr, Kb luma weights."""
    Kg = 1.0 - Kr - Kb
    fwd = np.array([
        [Kr, Kg, Kb],
        [-0.5 * Kr / (1.0 - Kb), -0.5 * Kg / (1.0 - Kb), 0.5],
        [0.5, -0.5 * Kg / (1.0 - Kr), -0.5 * Kb / (1.0 - Kr)],
    ], dtype=np.float64)
    return fwd, np.linalg.inv(fwd)


D65 = (0.3127, 0.3290)
M_SG3_TO_XYZ = rgb_to_xyz_matrix(0.730, 0.280, 0.140, 0.855, 0.100, -0.050, *D65)
M_SG3C_TO_XYZ = rgb_to_xyz_matrix(0.766, 0.275, 0.225, 0.800, 0.089, -0.087, *D65)
M_BT2020_TO_XYZ = rgb_to_xyz_matrix(0.708, 0.292, 0.170, 0.797, 0.131, 0.046, *D65)

GAMUT_SPECS = {
    "SGamut3": {
        "label": "S-Gamut3",
        "matrix": np.linalg.inv(M_BT2020_TO_XYZ) @ M_SG3_TO_XYZ,
        "thresh": np.array([0.92, 0.88, 0.94], dtype=np.float64),
    },
    "SGamut3Cine": {
        "label": "S-Gamut3.Cine",
        "matrix": np.linalg.inv(M_BT2020_TO_XYZ) @ M_SG3C_TO_XYZ,
        "thresh": np.array([0.90, 0.86, 0.92], dtype=np.float64),
    },
}

M709_FWD, M709_INV = ycbcr_matrices(0.2126, 0.0722)
M2020_FWD, M2020_INV = ycbcr_matrices(0.2627, 0.0593)
M_PR22_COMP = M709_INV @ M2020_FWD


def slog3_to_linear_full(v):
    """Sony S-Log3 Full Range (0-1023 normalized to [0, 1]) -> linear scene reflectance."""
    cv = np.asarray(v, dtype=np.float64) * 1023.0
    return np.where(
        cv >= 171.2102946929,
        np.power(10.0, (cv - 420.0) / 261.5) * (0.18 + 0.01) - 0.01,
        (cv - 95.0) * 0.01125000 / (171.2102946929 - 95.0),
    )


def nits_to_pq(L):
    """Absolute luminance in nits [0, 10000] -> SMPTE ST 2084 PQ code value [0, 1]."""
    L = np.asarray(L, dtype=np.float64)
    Y = np.clip(L / 10000.0, 0.0, 1.0)
    Ym1 = np.power(Y, M1)
    pq = np.power((C1 + C2 * Ym1) / (1.0 + C3 * Ym1), M2)
    return np.where(L <= 0.0, 0.0, pq)


def gamut_compress_bt2020(rgb2020, thresh, power=1.5):
    """
    ACES-RGC-inspired C1-smooth per-channel achromatic-distance compression in linear BT.2020.
    Maps d = (max - c)/max from [thresh, inf) smoothly into [thresh, 1.0), preserving d <= thresh.
    """
    a = np.max(rgb2020, axis=-1, keepdims=True)
    safe_a = np.where(a > 1e-12, a, 1.0)
    d = (a - rgb2020) / safe_a
    s = 1.0 - thresh
    u = np.maximum(d - thresh, 0.0)
    d_comp = np.where(
        d > thresh,
        thresh + u / np.power(1.0 + np.power(u / s, power), 1.0 / power),
        d,
    )
    out = a * (1.0 - d_comp)
    return np.where(a > 1e-12, np.maximum(out, 0.0), 0.0)


def build_lut(
    gamut="SGamut3",
    size=65,
    peak=1000.0,
    knee=350.0,
    diffuse_white=203.0,
    ootf_gamma=1.20,
    gamut_power=1.5,
    pr22_override_fix=False,
):
    """Compute a (size, size, size, 3) float64 3D LUT array ordered as [B, G, R, 3]."""
    spec = GAMUT_SPECS[gamut]
    g1 = np.linspace(0.0, 1.0, size, dtype=np.float64)
    # .cube specification: R varies fastest, then G, then B
    B, G, R = np.meshgrid(g1, g1, g1, indexing="ij")
    x = np.stack([R, G, B], axis=-1)

    if pr22_override_fix:
        x = x @ M_PR22_COMP.T

    # 1. S-Log3 Full Range -> Linear reflectance
    lin_cam = np.maximum(slog3_to_linear_full(x), 0.0)

    # 2. Camera gamut -> BT.2020 + C1-smooth gamut compression
    lin_2020 = lin_cam @ spec["matrix"].T
    lin_2020 = gamut_compress_bt2020(lin_2020, thresh=spec["thresh"], power=gamut_power)

    # 3. ITU-R BT.2100 luminance-based OOTF (gamma = 1.20, 100% diffuse white = 203 nits)
    Y_lin = lin_2020 @ LUMA_2020
    scale_ootf = np.where(
        Y_lin > 1e-12,
        diffuse_white * np.power(np.maximum(Y_lin, 1e-12), ootf_gamma - 1.0),
        0.0,
    )
    nits_rgb = lin_2020 * scale_ootf[..., None]

    # 4. Exact-luminance, exact-hue, C1-smooth highlight roll-off & path-to-white
    Y = nits_rgb @ LUMA_2020
    M = np.max(nits_rgb, axis=-1)
    s = peak - knee

    def rolloff(val):
        u = np.maximum(val - knee, 0.0)
        return np.where(val > knee, knee + s * (u / (u + s)), val)

    Y_out = rolloff(Y)
    M_out = rolloff(M)
    ratio = np.where(M > 1e-12, M_out / np.where(M > 1e-12, M, 1.0), 1.0)
    rgb_base = nits_rgb * ratio[..., None]
    Y_base = Y * ratio

    denom = M_out - Y_base
    t = np.where(denom > 1e-12, (Y_out - Y_base) / np.where(denom > 1e-12, denom, 1.0), 0.0)
    t = np.clip(t, 0.0, 1.0)
    rgb_final = rgb_base * (1.0 - t[..., None]) + M_out[..., None] * t[..., None]

    # 5. SMPTE ST 2084 PQ encoding
    return nits_to_pq(rgb_final)


def write_cube(path, lut, title, comments):
    """Write an Adobe .cube 3D LUT file with LF line endings for universal compatibility."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    size = lut.shape[0]
    flat = lut.reshape((-1, 3))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for c in comments:
            f.write(f"# {c}\n")
        f.write(f'TITLE "{title}"\n')
        f.write(f"LUT_3D_SIZE {size}\n")
        f.write("DOMAIN_MIN 0.0 0.0 0.0\n")
        f.write("DOMAIN_MAX 1.0 1.0 1.0\n")
        f.writelines(f"{r:.6f} {g:.6f} {b:.6f}\n" for r, g, b in flat)


def generate_standard_suite(out_root):
    """Generate the full curated suite of 10 .cube LUTs."""
    jobs = [
        # 65x65x65 Post-production / NLE
        ("luts/65x65x65", "SGamut3",     65, 1000.0, 350.0, False),
        ("luts/65x65x65", "SGamut3",     65, 2000.0, 700.0, False),
        ("luts/65x65x65", "SGamut3Cine", 65, 1000.0, 350.0, False),
        ("luts/65x65x65", "SGamut3Cine", 65, 2000.0, 700.0, False),
        # 33x33x33 Camera / External HDR Monitor (Atomos, SmallHD, Portkeys, etc.)
        ("luts/33x33x33", "SGamut3",     33, 1000.0, 350.0, False),
        ("luts/33x33x33", "SGamut3",     33, 2000.0, 700.0, False),
        ("luts/33x33x33", "SGamut3Cine", 33, 1000.0, 350.0, False),
        ("luts/33x33x33", "SGamut3Cine", 33, 2000.0, 700.0, False),
        # Premiere Pro 22-24 Color Space Override -> Rec.2100 PQ YCbCr Matrix Fix
        ("luts/premiere_v22_v24_override_fix", "SGamut3",     65, 1000.0, 350.0, True),
        ("luts/premiere_v22_v24_override_fix", "SGamut3Cine", 65, 1000.0, 350.0, True),
    ]

    generated = []
    for subdir, gamut, size, peak, knee, pr22 in jobs:
        spec = GAMUT_SPECS[gamut]
        suffix = "_Pr22OverrideFix" if pr22 else ""
        fname = f"Sony_SLog3_{gamut}_to_Rec2100_PQ_{int(peak)}nits_{size}{suffix}.cube"
        title = f"Sony S-Log3 {spec['label']} to Rec.2100 PQ {int(peak)}nits ({size}){' Pr22Fix' if pr22 else ''}"
        t_str = ", ".join(f"{c}={v:.2f}" for c, v in zip("RGB", spec["thresh"]))

        comments = [
            f"Sony S-Log3 / {spec['label']} (Full Range 0-1023) -> ITU-R BT.2100 PQ (BT.2020, Peak {int(peak)} nits)",
            "Anchor: ITU-R BT.2408 (100% Diffuse White = 203 nits, 18% Gray = 25.9 nits, Luminance OOTF gamma = 1.20)",
            f"Gamut Mapping: ACES-RGC-style C1-smooth compression ({t_str}, p=1.5), zero negative clipping",
            f"Highlight Roll-off: C1-smooth rational knee above {int(knee)} nits -> {int(peak)} nits, exact-luminance & hue-preserving path-to-white",
        ]
        if pr22:
            comments.append(
                "WARNING: Includes inverse YCbCr matrix (M709_inv @ M2020_fwd) ONLY for Premiere Pro 22-24 when Rec.709-coded Sony MP4 is overridden to Rec.2100 PQ (9,16,9)."
            )
        else:
            comments.append(
                "Standard S-Log3 RGB input (compatible with DaVinci Resolve, Premiere Pro 25.2+, CapCut, FFmpeg, and HDR monitors)."
            )

        lut = build_lut(
            gamut=gamut,
            size=size,
            peak=peak,
            knee=knee,
            pr22_override_fix=pr22,
        )
        out_path = os.path.join(out_root, subdir, fname)
        write_cube(out_path, lut, title, comments)
        generated.append(out_path)
        print(f"[OK] {os.path.relpath(out_path, out_root)} ({os.path.getsize(out_path):,} bytes)")
    return generated


def main():
    parser = argparse.ArgumentParser(
        description="Generate Sony S-Log3 to ITU-R BT.2100 PQ technical 3D LUTs (.cube)."
    )
    parser.add_argument(
        "--out-dir",
        default=os.path.dirname(os.path.abspath(__file__)),
        help="Repository root directory to write luts/ into (default: script directory).",
    )
    parser.add_argument("--custom", action="store_true", help="Generate a single custom LUT instead of the full suite.")
    parser.add_argument("--gamut", choices=["SGamut3", "SGamut3Cine"], default="SGamut3")
    parser.add_argument("--size", type=int, default=65, choices=[17, 33, 65])
    parser.add_argument("--peak", type=float, default=1000.0)
    parser.add_argument("--knee", type=float, default=350.0)
    parser.add_argument("--diffuse-white", type=float, default=203.0)
    parser.add_argument("--ootf-gamma", type=float, default=1.20)
    parser.add_argument("--pr22-override-fix", action="store_true")
    parser.add_argument("--output", default=None, help="Output .cube file path (used with --custom).")
    args = parser.parse_args()

    if args.custom:
        lut = build_lut(
            gamut=args.gamut,
            size=args.size,
            peak=args.peak,
            knee=args.knee,
            diffuse_white=args.diffuse_white,
            ootf_gamma=args.ootf_gamma,
            pr22_override_fix=args.pr22_override_fix,
        )
        suffix = "_Pr22OverrideFix" if args.pr22_override_fix else ""
        out_path = args.output or os.path.join(
            args.out_dir,
            f"Sony_SLog3_{args.gamut}_to_Rec2100_PQ_{int(args.peak)}nits_{args.size}{suffix}.cube",
        )
        title = f"Sony S-Log3 {args.gamut} to Rec.2100 PQ {int(args.peak)}nits ({args.size})"
        comments = [
            f"Custom LUT: Sony S-Log3 / {args.gamut} -> BT.2100 PQ (Peak {args.peak} nits, Knee {args.knee} nits, White {args.diffuse_white} nits, OOTF {args.ootf_gamma})",
        ]
        write_cube(out_path, lut, title, comments)
        print(f"[OK] {out_path} ({os.path.getsize(out_path):,} bytes)")
    else:
        generate_standard_suite(args.out_dir)


if __name__ == "__main__":
    main()
