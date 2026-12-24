#!/usr/bin/env python3
"""
Automated mathematical & perceptual verification suite for all generated .cube LUTs.
"""

import glob
import os
import sys
import numpy as np

from generate_luts import (
    C1, C2, C3, M1, M2, LUMA_2020, D65,
    M_BT2020_TO_XYZ, M_SG3_TO_XYZ, M_SG3C_TO_XYZ,
    M709_FWD, M2020_INV, rgb_to_xyz_matrix, nits_to_pq,
)

M_709_TO_XYZ = rgb_to_xyz_matrix(0.640, 0.330, 0.300, 0.600, 0.150, 0.060, *D65)
M_709_TO_2020 = np.linalg.inv(M_BT2020_TO_XYZ) @ M_709_TO_XYZ
M_709_TO_SG3 = np.linalg.inv(M_SG3_TO_XYZ) @ M_709_TO_XYZ
M_709_TO_SG3C = np.linalg.inv(M_SG3C_TO_XYZ) @ M_709_TO_XYZ
M_PR22_ERR = M2020_INV @ M709_FWD


def pq_to_nits(V):
    V = np.clip(V, 0.0, 1.0)
    Vp = np.power(V, 1.0 / M2)
    return np.power(np.maximum(Vp - C1, 0.0) / (C2 - C3 * Vp), 1.0 / M1) * 10000.0


def linear_to_slog3_full(x):
    x = np.asarray(x, dtype=np.float64)
    cv = np.where(
        x >= 0.01125,
        420.0 + np.log10((x + 0.01) / 0.19) * 261.5,
        x * (171.2102946929 - 95.0) / 0.01125 + 95.0,
    )
    return cv / 1023.0


def load_cube(path):
    with open(path, "rb") as fb:
        raw = fb.read()
    assert b"\r\n" not in raw, f"{path}: contains CRLF line endings (expected LF)!"

    size = None
    dmin = None
    dmax = None
    data = []
    for line in raw.decode("utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("TITLE"):
            continue
        if s.startswith("LUT_3D_SIZE"):
            size = int(s.split()[1])
        elif s.startswith("DOMAIN_MIN"):
            dmin = [float(x) for x in s.split()[1:4]]
        elif s.startswith("DOMAIN_MAX"):
            dmax = [float(x) for x in s.split()[1:4]]
        else:
            p = s.split()
            assert len(p) == 3, f"Bad line: {s}"
            data.append((float(p[0]), float(p[1]), float(p[2])))

    assert size in (17, 33, 65), f"Unexpected size {size}"
    assert dmin == [0.0, 0.0, 0.0] and dmax == [1.0, 1.0, 1.0], f"Non-standard domain {dmin}..{dmax}"
    arr = np.array(data, dtype=np.float64)
    assert arr.shape == (size ** 3, 3), f"Expected {size**3} entries, got {arr.shape[0]}"
    assert np.all(np.isfinite(arr)), "Contains NaN/Inf"
    assert arr.min() >= 0.0 and arr.max() <= 1.0, f"Out of [0,1]: {arr.min()}..{arr.max()}"
    return size, arr.reshape((size, size, size, 3))


def tetrahedral_sample(lut, rgb):
    N = lut.shape[0]
    p = np.clip(rgb, 0.0, 1.0) * (N - 1)
    r0, g0, b0 = np.floor(p).astype(int)
    r1, g1, b1 = min(r0 + 1, N - 1), min(g0 + 1, N - 1), min(b0 + 1, N - 1)
    x, y, z = p[0] - r0, p[1] - g0, p[2] - b0

    c000 = lut[b0, g0, r0]; c100 = lut[b0, g0, r1]
    c010 = lut[b0, g1, r0]; c001 = lut[b1, g0, r0]
    c110 = lut[b0, g1, r1]; c101 = lut[b1, g0, r1]
    c011 = lut[b1, g1, r0]; c111 = lut[b1, g1, r1]

    if x >= y:
        if y >= z:
            return c000 + (c100 - c000)*x + (c110 - c100)*y + (c111 - c110)*z
        if x >= z:
            return c000 + (c100 - c000)*x + (c111 - c101)*y + (c101 - c100)*z
        return c000 + (c101 - c001)*x + (c111 - c101)*y + (c001 - c000)*z
    if z > y:
        return c000 + (c111 - c011)*x + (c011 - c001)*y + (c001 - c000)*z
    if z > x:
        return c000 + (c111 - c011)*x + (c010 - c000)*y + (c011 - c010)*z
    return c000 + (c110 - c010)*x + (c010 - c000)*y + (c111 - c110)*z


def verify_file(path):
    name = os.path.basename(path)
    is_cine = "SGamut3Cine" in name
    is_pr22 = "Pr22OverrideFix" in name
    peak = 2000.0 if "2000nits" in name else 1000.0

    size, cube = load_cube(path)
    idx = np.arange(size)
    diag = cube[idx, idx, idx, :]
    neutral_div = np.max(np.abs(diag - diag[:, 0:1]))
    assert neutral_div == 0.0, f"{name}: neutral axis divergence {neutral_div}"

    zero_partial = int(np.sum((np.sum(cube == 0.0, axis=-1) > 0) & (np.sum(cube == 0.0, axis=-1) < 3)))
    assert zero_partial == 0, f"{name}: found {zero_partial} partial zero-clamped nodes!"

    max_nits = float(pq_to_nits(cube.max()))
    assert 0.90 * peak < max_nits <= peak + 0.5, f"{name}: unexpected peak {max_nits:.2f} nits"

    dR = np.diff(cube[..., 0], axis=2).min()
    dG = np.diff(cube[..., 1], axis=1).min()
    dB = np.diff(cube[..., 2], axis=0).min()
    if not is_pr22:
        assert dR >= -1e-6 and dG >= -1e-6 and dB >= -5e-4, f"{name}: non-monotonic ({dR}, {dG}, {dB})"

    # End-to-end BT.2408 & midtone color accuracy checks
    M_709_to_cam = M_709_TO_SG3C if is_cine else M_709_TO_SG3
    max_cv_err = 0.0
    for cname, rgb709 in [
        ("18% Gray", [0.18, 0.18, 0.18]),
        ("100% White", [1.0, 1.0, 1.0]),
        ("Skin Tone", [0.42, 0.27, 0.20]),
        ("Foliage", [0.09, 0.22, 0.06]),
        ("Blue Sky", [0.14, 0.26, 0.52]),
        ("Red", [0.45, 0.05, 0.04]),
    ]:
        rgb709 = np.array(rgb709, dtype=np.float64)
        sl = linear_to_slog3_full(M_709_to_cam @ rgb709)
        inp = (M_PR22_ERR @ sl) if is_pr22 else sl
        pq_out = tetrahedral_sample(cube, inp)
        lin2020 = M_709_TO_2020 @ rgb709
        Y_ref = lin2020 @ LUMA_2020
        pq_ref = nits_to_pq(203.0 * (Y_ref ** 0.2) * lin2020)
        err_cv = float(np.max(np.abs(pq_out - pq_ref)) * 1023.0)
        max_cv_err = max(max_cv_err, err_cv)

    cv_tol = 0.15 if size == 65 else 0.50
    assert max_cv_err <= cv_tol, f"{name}: midtone color error {max_cv_err:.3f} CV > {cv_tol}"

    print(
        f"[PASS] {name:62s} | {size:2d}^3 | peak={max_nits:7.2f} nits | "
        f"pzero={zero_partial} | min_d=({dR:+.5f},{dG:+.5f},{dB:+.5f}) | max_mid_err={max_cv_err:.3f} CV"
    )


def main():
    root = os.path.dirname(os.path.abspath(__file__))
    files = sorted(glob.glob(os.path.join(root, "luts", "**", "*.cube"), recursive=True))
    if not files:
        print("No .cube files found under luts/!", file=sys.stderr)
        sys.exit(1)
    for f in files:
        verify_file(f)
    print(f"\nAll {len(files)} LUT files passed every verification check!")


if __name__ == "__main__":
    main()
