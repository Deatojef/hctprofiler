"""CIE conversions used for demo scans and ΔE reporting. PCS is D50, 2°."""

from __future__ import annotations

import math

D50 = (96.422, 100.0, 82.521)


def xyz_to_lab(xyz: tuple[float, float, float], white: tuple[float, float, float] = D50) -> tuple[float, float, float]:
    x, y, z = xyz
    xr, yr, zr = x / white[0], y / white[1], z / white[2]

    def f(t: float) -> float:
        delta = 6 / 29
        return t ** (1 / 3) if t > delta**3 else t / (3 * delta**2) + 4 / 29

    fx, fy, fz = f(xr), f(yr), f(zr)
    L = 116 * fy - 16
    a = 500 * (fx - fy)
    b = 200 * (fy - fz)
    return (L, a, b)


def lab_to_xyz(lab: tuple[float, float, float], white: tuple[float, float, float] = D50) -> tuple[float, float, float]:
    L, a, b = lab
    fy = (L + 16) / 116
    fx = a / 500 + fy
    fz = fy - b / 200
    delta = 6 / 29

    def finv(t: float) -> float:
        return t**3 if t > delta else 3 * delta**2 * (t - 4 / 29)

    return (white[0] * finv(fx), white[1] * finv(fy), white[2] * finv(fz))


def delta_e76(lab1: tuple[float, float, float], lab2: tuple[float, float, float]) -> float:
    return math.sqrt(sum((p - q) ** 2 for p, q in zip(lab1, lab2)))


def xyz_d50_to_srgb(xyz: tuple[float, float, float]) -> tuple[float, float, float]:
    """Bradford chromatic adaptation D50→D65, then sRGB. Clipped to 0–1."""
    x, y, z = [c / 100.0 for c in xyz]
    # Bradford D50 to D65
    m_a = (
        (0.8951, 0.2664, -0.1614),
        (-0.7502, 1.7135, 0.0367),
        (0.0389, -0.0685, 1.0296),
    )
    m_a_inv = (
        (0.9869929, -0.1470543, 0.1599627),
        (0.4323053, 0.5183603, 0.0492912),
        (-0.0085287, 0.0400428, 0.9684867),
    )
    d50 = (0.96422, 1.0, 0.82521)
    d65 = (0.95047, 1.0, 1.08883)

    def matvec(m, v):
        return (
            m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
        )

    cone_s = matvec(m_a, d50)
    cone_d = matvec(m_a, d65)
    cone = matvec(m_a, (x, y, z))
    adapted = (
        cone[0] * cone_d[0] / cone_s[0],
        cone[1] * cone_d[1] / cone_s[1],
        cone[2] * cone_d[2] / cone_s[2],
    )
    xyz_d65 = matvec(m_a_inv, adapted)
    # sRGB
    r = 3.2404542 * xyz_d65[0] - 1.5371385 * xyz_d65[1] - 0.4985314 * xyz_d65[2]
    g = -0.9692660 * xyz_d65[0] + 1.8760108 * xyz_d65[1] + 0.0415560 * xyz_d65[2]
    b = 0.0556434 * xyz_d65[0] - 0.2040259 * xyz_d65[1] + 1.0572252 * xyz_d65[2]

    def compand(c: float) -> float:
        c = max(0.0, min(1.0, c))
        return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1 / 2.4)) - 0.055

    return (compand(r), compand(g), compand(b))
