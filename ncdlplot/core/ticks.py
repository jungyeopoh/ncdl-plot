"""Axis ranges, tick positions and tick labels (R-AXIS-03 ... R-AXIS-07)."""
from __future__ import annotations

import math

import numpy as np

NICE_STEPS = (1.0, 2.0, 2.5, 5.0)
EPS = 1e-9


def nice_step(span: float, target: int = 5) -> float:
    if span <= 0 or not math.isfinite(span):
        return 1.0
    raw = span / target
    k = 10 ** math.floor(math.log10(raw))
    best = min((s * k for s in NICE_STEPS + (10.0,)), key=lambda s: abs(span / s - target))
    return best


def nice_range(lo: float, hi: float, target: int = 5) -> tuple[float, float, float]:
    """R-AXIS-05: round the range out to major positions."""
    if not (math.isfinite(lo) and math.isfinite(hi)):
        return 0.0, 1.0, 0.2
    if hi < lo:
        lo, hi = hi, lo
    if hi == lo:
        pad = abs(lo) * 0.1 or 1.0
        lo, hi = lo - pad, hi + pad
    # try every nice step; prefer the least empty space, then a count of majors near `target`
    span = hi - lo
    k0 = math.floor(math.log10(span / target))
    best = None
    for k in (k0 - 1, k0, k0 + 1):
        for s in NICE_STEPS:
            step = s * 10.0 ** k
            a = math.floor(lo / step + EPS) * step
            b = math.ceil(hi / step - EPS) * step
            if 0 <= lo and 0 < a <= step:  # keep 0 as the lower end when data starts near 0 (Origin habit)
                a = 0.0
            n = round((b - a) / step)
            if not 4 <= n <= 8:
                continue
            cost = (b - a - span) / span + 0.04 * abs(n - target) + (0.03 if s == 2.5 else 0.0)
            if best is None or cost < best[0]:
                best = (cost, a, b, step)
    if best is None:
        step = nice_step(span, target)
        best = (0, math.floor(lo / step + EPS) * step, math.ceil(hi / step - EPS) * step, step)
    _, a, b, step = best
    return _clean(a), _clean(b), _clean(step)


def _clean(v: float) -> float:
    return float(f"{v:.12g}")


def linear_majors(lo: float, hi: float, step: float, first: float | None = None) -> list[float]:
    """Majors inside [lo, hi] only (R-AXIS-06)."""
    a, b = min(lo, hi), max(lo, hi)
    tol = abs(step) * 1e-6
    start = first if first is not None else math.ceil((a - tol) / step) * step
    n = int(math.floor((b - start + tol) / step)) + 1
    vals = [_clean(start + i * step) for i in range(max(n, 0))]
    return [v for v in vals if a - tol <= v <= b + tol]


def linear_minors(lo: float, hi: float, step: float, n_minor: int, first: float | None = None) -> list[float]:
    if n_minor <= 0:
        return []
    a, b = min(lo, hi), max(lo, hi)
    sub = step / (n_minor + 1)
    tol = abs(sub) * 1e-6
    origin = first if first is not None else 0.0
    k0 = math.floor((a - origin) / sub) - 1
    k1 = math.ceil((b - origin) / sub) + 1
    out = []
    for k in range(k0, k1 + 1):
        if k % (n_minor + 1) == 0:
            continue
        v = origin + k * sub
        if a - tol <= v <= b + tol:
            out.append(_clean(v))
    return out


def decimals_for(values: list[float], step: float | None = None) -> int:
    """R-AXIS-07: one number of decimals per axis."""
    cands = list(values) + ([step] if step else [])
    d = 0
    for v in cands:
        s = f"{abs(v):.10f}".rstrip("0")
        if "." in s:
            d = max(d, len(s.split(".")[1]))
    return min(d, 6)


def format_linear(v: float, decimals: int) -> str:
    s = f"{v:.{decimals}f}"
    if float(s) == 0:
        s = s.lstrip("-")
    return s.replace("-", "−")


def log_range(lo: float, hi: float) -> tuple[float, float]:
    lo, hi = max(lo, 1e-300), max(hi, 1e-300)
    return 10.0 ** math.floor(math.log10(lo) + EPS), 10.0 ** math.ceil(math.log10(hi) - EPS)


def log_majors(lo: float, hi: float, every: int = 1) -> list[float]:
    """R-AXIS-04: powers of ten inside the range."""
    a, b = math.log10(min(lo, hi)), math.log10(max(lo, hi))
    n0, n1 = math.ceil(a - EPS), math.floor(b + EPS)
    return [10.0 ** n for n in range(n0, n1 + 1) if (n - n0) % every == 0]


def log_minors(lo: float, hi: float) -> list[float]:
    """R-AXIS-04: minors at 2-9 x 10^n, no labels."""
    a, b = min(lo, hi), max(lo, hi)
    out = []
    for n in range(math.floor(math.log10(a)) - 1, math.ceil(math.log10(b)) + 1):
        for m in range(2, 10):
            v = m * 10.0 ** n
            if a * (1 - 1e-9) <= v <= b * (1 + 1e-9):
                out.append(v)
    return out


def format_sci(v: float, decimals: int | None = None) -> str:
    """Origin's 'Scientific' tick label: 1E-8, 2.5E3, 0 (F-029)."""
    if v == 0:
        return "0"
    e = int(math.floor(math.log10(abs(v)) + EPS))
    m = v / 10.0 ** e
    txt = f"{m:.{decimals}f}" if decimals is not None else f"{m:.3g}"
    if decimals is None and "." in txt:
        txt = txt.rstrip("0").rstrip(".")
    return f"{txt}E{e}".replace("-", "−")


def format_pow10(v: float, decimals: int | None = None) -> str:
    """10^-3 or 2.5×10^-3 as math text (F-029)."""
    if v == 0:
        return "0"
    e = int(math.floor(math.log10(abs(v)) + EPS))
    m = v / 10.0 ** e
    if abs(m - round(m)) < 1e-9 and round(m) in (1, -1):
        return (r"$-10^{%d}$" if m < 0 else r"$10^{%d}$") % e
    mt = f"{m:.{decimals}f}" if decimals is not None else f"{m:.3g}"
    return r"$%s\times10^{%d}$" % (mt.replace("-", "−"), e)


def format_decimal_any(v: float, decimals: int | None = None) -> str:
    """Plain number for any size (log axes as 0.001, 0.01 ... 100)."""
    if decimals is None:
        decimals = max(0, -int(math.floor(math.log10(abs(v)) + EPS))) if v else 0
    return format_linear(v, decimals)


def format_log(v: float) -> str:
    n = int(round(math.log10(v)))
    return r"$10^{%d}$" % n


def finite_minmax(arrays) -> tuple[float, float]:
    lo, hi = math.inf, -math.inf
    for a in arrays:
        a = np.asarray(a, dtype=float)
        a = a[np.isfinite(a)]
        if a.size:
            lo, hi = min(lo, a.min()), max(hi, a.max())
    return lo, hi


# ---------------------------------------------------------------- probability axis (O-016, Origin "Probability")
PROB_TICKS = (0.01, 0.1, 1, 5, 10, 20, 30, 50, 70, 80, 90, 95, 99, 99.9, 99.99)
PROB_WIDE = (0.01, 0.1, 1, 10, 50, 90, 99, 99.9, 99.99)       # labelled when the axis spans past 1-99 %


def norm_ppf(p):
    """Inverse standard normal CDF (Acklam, |rel. error| < 1.2e-9); p in (0, 1). numpy only (no scipy)."""
    a = (-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02,
         -3.066479806614716e+01, 2.506628277459239e+00)
    b = (-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01,
         -1.328068155288572e+01)
    c = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00,
         4.374664141464968e+00, 2.938163982698783e+00)
    d = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00)
    p = np.clip(np.asarray(p, dtype=float), 1e-12, 1 - 1e-12)
    out = np.empty_like(p)
    lo, hi = p < 0.02425, p > 1 - 0.02425
    mid = ~(lo | hi)
    q = np.sqrt(-2 * np.log(p[lo]))
    out[lo] = (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
              ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = np.sqrt(-2 * np.log(1 - p[hi]))
    out[hi] = -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p[mid] - 0.5
    r = q * q
    out[mid] = (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    return out


def norm_cdf(z):
    z = np.asarray(z, dtype=float)
    return 0.5 * (1 + np.vectorize(math.erf, otypes=[float])(z / math.sqrt(2)))


def prob_range(data_lo: float, data_hi: float) -> tuple[float, float]:
    """Smallest standard probability ticks (%) around the data."""
    lo = max([t for t in PROB_TICKS if t <= data_lo] or [PROB_TICKS[0]])
    hi = min([t for t in PROB_TICKS if t >= data_hi] or [PROB_TICKS[-1]])
    return lo, hi


def format_prob(v: float) -> str:
    return f"{v:g}"


# ---------------------------------------------------------------- ln / log2 / reciprocal axes (O-016)
def base_range(lo: float, hi: float, base: float) -> tuple[float, float]:
    """Whole powers of `base` around positive data."""
    lo = max(lo, 1e-300)
    return base ** math.floor(math.log(lo, base) + EPS), base ** math.ceil(math.log(hi, base) - EPS)


def base_majors(lo: float, hi: float, base: float) -> list[float]:
    n0, n1 = math.ceil(math.log(lo, base) - EPS), math.floor(math.log(hi, base) + EPS)
    return [base ** n for n in range(n0, n1 + 1)]


def format_base(v: float, base: float) -> str:
    if base == 2:
        return format_decimal_any(v)
    n = round(math.log(v))
    return "$e^{%d}$" % n if n not in (0, 1) else ("1" if n == 0 else "$e$")


def recip(v):
    v = np.asarray(v, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(v == 0, np.inf, 1.0 / v)


def thin_on_reciprocal(majors: list[float], lo: float, hi: float, min_frac: float = 0.11) -> list[float]:
    """Linear tick values crowd at one end of a 1/x axis: keep those at least min_frac of the axis apart."""
    span = abs(1 / lo - 1 / hi) if lo and hi else 0
    kept: list[float] = []
    for v in sorted(majors, key=lambda t: 1 / t if t else math.inf):
        if v == 0:
            continue
        if not kept or abs(1 / v - 1 / kept[-1]) >= min_frac * span:
            kept.append(v)
    return sorted(kept)
