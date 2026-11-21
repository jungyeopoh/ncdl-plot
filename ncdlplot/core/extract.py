"""Transistor numbers read off a transfer curve (I_D vs V_G), shown in the Checks tab (B-041).

Deterministic and conservative: SS is only taken where the current is clearly above the noise floor
and below the on-state, so a noisy off-current cannot produce a fake steep slope.
"""
from __future__ import annotations

import math

import numpy as np


def transfer_numbers(v, i) -> dict | None:
    """v in volts, i in amperes (signs as measured). Returns on/off ratio and the steepest
    subthreshold swing (mV/dec) with the gate voltage where it occurs; None if the curve is too short."""
    v, i = np.asarray(v, float), np.abs(np.asarray(i, float))
    ok = np.isfinite(v) & np.isfinite(i) & (i > 0)
    v, i = v[ok], i[ok]
    if v.size < 8:
        return None
    i_max, i_min = float(i.max()), float(np.percentile(i, 2))
    if i_min <= 0 or i_max / i_min < 100:          # less than two decades: not a transfer curve
        return None
    out = {"on_off": i_max / i_min}
    lo, hi = math.log10(i_min) + 1.0, math.log10(i_max) - 1.0   # skip the floor and the on-state
    logi = np.log10(i)
    best = None
    for k in range(v.size - 2):                    # 3-point least-squares slope along the sweep order
        vv, ll = v[k:k + 3], logi[k:k + 3]
        if np.ptp(vv) <= 0 or ll.min() < lo or ll.max() > hi:
            continue
        slope = np.polyfit(vv, ll, 1)[0]           # decades per volt
        if slope == 0:
            continue
        ss = 1000.0 / abs(slope)
        if best is None or ss < best[0]:
            best = (ss, float(vv.mean()))
    if best is not None:
        out["ss_mv_dec"], out["ss_at_v"] = best
    return out


def describe(numbers: dict) -> str:
    exp = int(math.floor(math.log10(numbers["on_off"])))
    txt = f"on/off {numbers['on_off'] / 10 ** exp:.1f}×10^{exp}"
    if "ss_mv_dec" in numbers:
        txt += f", SS {numbers['ss_mv_dec']:.0f} mV/dec at {numbers['ss_at_v']:+.2f} V".replace("-", "−")
    return txt
