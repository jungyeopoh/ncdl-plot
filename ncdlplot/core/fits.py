"""Curve fits for device figures (B-014): numpy only, deterministic.

Models (x and y in the units shown on the axes):
  linear      y = a + b*x
  exp         y = y0 + A*exp(-x/tau)                        (decay, e.g. retention, relaxation)
  double_exp  y = y0 + A1*exp(-x/tau1) + A2*exp(-x/tau2)    (PPF index vs pulse interval)
  saturation  y = y0 + A*(1 - exp(-x/tau))                  (LTP-like growth)
  power       y = A*x^b                                     (fitted on log-log, x>0 and y>0)
  gauss       y = y0 + A*exp(-(x-xc)^2 / (2 w^2))           (one peak: XPS / Raman / PL; FWHM = 2.3548 w)
              on a histogram: the normal distribution of the values (mean, standard deviation), as Origin's
              "Distribution curve: Normal" - see normal_curve()

Exponential models are solved by variable projection: for fixed time constants the
amplitudes are a linear least-squares problem, so only the time constants are searched
(log grid, then golden-section or Nelder-Mead refinement in log space). No random starts.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

MODELS = ("linear", "exp", "double_exp", "saturation", "power", "gauss")
EQUATIONS = {
    "linear": "y = a + b·x",
    "exp": "y = y0 + A·exp(−x/τ)",
    "double_exp": "y = y0 + A1·exp(−x/τ1) + A2·exp(−x/τ2)",
    "saturation": "y = y0 + A·(1 − exp(−x/τ))",
    "power": "y = A·x^b",
    "gauss": "y = y0 + A·exp(−(x−xc)²/(2w²))",
    "normal": "normal distribution (mean, standard deviation)",
}


@dataclass
class FitResult:
    model: str
    params: dict[str, float]
    r2: float
    n: int
    xfit: np.ndarray = field(repr=False, default_factory=lambda: np.zeros(0))
    yfit: np.ndarray = field(repr=False, default_factory=lambda: np.zeros(0))

    @property
    def equation(self) -> str:
        return EQUATIONS[self.model]


def _lsq(basis: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float]:
    coef, *_ = np.linalg.lstsq(basis, y, rcond=None)
    r = y - basis @ coef
    return coef, float(r @ r)


def _exp_basis(xs: np.ndarray, taus) -> np.ndarray:
    return np.column_stack([np.ones_like(xs)] + [np.exp(-xs / t) for t in taus])


def _golden(f, a: float, b: float, iters: int = 60) -> float:
    g = (math.sqrt(5) - 1) / 2
    c, d = b - g * (b - a), a + g * (b - a)
    fc, fd = f(c), f(d)
    for _ in range(iters):
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - g * (b - a)
            fc = f(c)
        else:
            a, c, fc = c, d, fd
            d = a + g * (b - a)
            fd = f(d)
    return (a + b) / 2


def _nelder_mead(f, x0: np.ndarray, step: float = 0.2, iters: int = 400) -> np.ndarray:
    n = len(x0)
    pts = [x0] + [x0 + step * np.eye(n)[i] for i in range(n)]
    vals = [f(p) for p in pts]
    for _ in range(iters):
        order = np.argsort(vals)
        pts, vals = [pts[i] for i in order], [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) <= 1e-14 * (abs(vals[0]) + 1e-300):
            break
        c = np.mean(pts[:-1], axis=0)
        xr = c + (c - pts[-1])
        fr = f(xr)
        if fr < vals[0]:
            xe = c + 2 * (c - pts[-1])
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = c + 0.5 * (pts[-1] - c)
            fcv = f(xc)
            if fcv < vals[-1]:
                pts[-1], vals[-1] = xc, fcv
            else:
                pts = [pts[0]] + [pts[0] + 0.5 * (p - pts[0]) for p in pts[1:]]
                vals = [vals[0]] + [f(p) for p in pts[1:]]
    return pts[int(np.argmin(vals))]


def fit(x, y, model: str, x_range: tuple[float, float] | None = None, n_curve: int = 300) -> FitResult:
    """Fit y(x); x_range limits the points used and the drawn curve (plotted units)."""
    if model not in MODELS:
        raise ValueError(f"unknown fit model '{model}' (choose from {', '.join(MODELS)})")
    x, y = np.asarray(x, float), np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    if x_range is not None:
        lo, hi = sorted(x_range)
        ok &= (x >= lo) & (x <= hi)
    if model == "power":
        ok &= (x > 0) & (y > 0)
    x, y = x[ok], y[ok]
    need = {"linear": 2, "exp": 4, "saturation": 4, "double_exp": 6, "power": 2, "gauss": 5}[model]
    if x.size < need:
        raise ValueError(f"{model} fit needs at least {need} points (got {x.size})")
    x0, span = float(x.min()), float(x.max() - x.min())
    if span <= 0:
        raise ValueError("fit needs more than one x value")
    xs = x - x0                                   # shifted for conditioning; amplitudes converted back
    sst = float(np.sum((y - y.mean()) ** 2)) or 1e-300
    params: dict[str, float]

    if model == "linear":
        coef, sse = _lsq(np.column_stack([np.ones_like(x), x]), y)
        params = {"a": coef[0], "b": coef[1]}
        f = lambda t: coef[0] + coef[1] * t                                  # noqa: E731
    elif model == "power":
        b, ln_a = np.polyfit(np.log(x), np.log(y), 1)
        params = {"A": math.exp(ln_a), "b": b}
        f = lambda t: math.exp(ln_a) * np.power(t, b)                        # noqa: E731
        sse = float(np.sum((y - f(x)) ** 2))
    elif model in ("exp", "saturation"):
        dx = np.diff(np.unique(xs))
        lo_t, hi_t = math.log(max(dx.min() * 0.2, span * 1e-4)), math.log(span * 50)
        cost = lambda lt: _lsq(_exp_basis(xs, [math.exp(lt)]), y)[1]        # noqa: E731
        grid = np.linspace(lo_t, hi_t, 160)
        i = int(np.argmin([cost(g) for g in grid]))
        lt = _golden(cost, grid[max(i - 1, 0)], grid[min(i + 1, grid.size - 1)])
        tau = math.exp(lt)
        (c, bshift), sse = _lsq(_exp_basis(xs, [tau]), y)
        amp = bshift * math.exp(x0 / tau)          # amplitude referred to x = 0
        f = lambda t: c + bshift * np.exp(-(t - x0) / tau)                   # noqa: E731
        params = ({"y0": c, "A": amp, "tau": tau} if model == "exp" else
                  {"y0": c + amp, "A": -amp, "tau": tau})
    elif model == "gauss":
        # variable projection: for fixed centre and width, offset and amplitude are linear
        def basis(xc, w):
            return np.column_stack([np.ones_like(x), np.exp(-((x - xc) ** 2) / (2 * w * w))])

        def cost_g(p):
            xc, lw = p
            if not (x0 - span <= xc <= x0 + 2 * span):
                return 1e300
            return _lsq(basis(xc, math.exp(lw)), y)[1]
        dxu = np.diff(np.unique(x))
        lws = np.linspace(math.log(max(float(dxu.min()) if dxu.size else span / 50, span / 500)), math.log(span), 40)
        xcs = np.linspace(x0, x0 + span, 81)
        best = min((cost_g((xc, lw)), xc, lw) for xc in xcs for lw in lws)
        xc, lw = _nelder_mead(cost_g, np.array(best[1:]))
        w = math.exp(lw)
        (c, amp), sse = _lsq(basis(xc, w), y)
        params = {"y0": c, "A": amp, "xc": xc, "w": w, "FWHM": 2 * math.sqrt(2 * math.log(2)) * w}
        f = lambda t: c + amp * np.exp(-((t - xc) ** 2) / (2 * w * w))       # noqa: E731
    else:  # double_exp
        dx = np.diff(np.unique(xs))
        lo_t, hi_t = math.log(max(dx.min() * 0.2, span * 1e-4)), math.log(span * 50)
        g = np.linspace(lo_t, hi_t, 48)

        def cost2(p):
            if p[0] >= p[1] - 1e-6 or min(p) < lo_t - 2 or max(p) > hi_t + 2:
                return 1e300
            return _lsq(_exp_basis(xs, np.exp(p)), y)[1]
        best = min(((cost2(np.array([a, b])), a, b) for ia, a in enumerate(g) for b in g[ia + 1:]))
        p = _nelder_mead(cost2, np.array(best[1:]))
        t1, t2 = math.exp(p[0]), math.exp(p[1])
        (c, b1, b2), sse = _lsq(_exp_basis(xs, [t1, t2]), y)
        f = lambda t: c + b1 * np.exp(-(t - x0) / t1) + b2 * np.exp(-(t - x0) / t2)   # noqa: E731
        params = {"y0": c, "A1": b1 * math.exp(x0 / t1), "tau1": t1, "A2": b2 * math.exp(x0 / t2), "tau2": t2}

    lo, hi = (sorted(x_range) if x_range is not None else (x0, x0 + span))
    if model == "power":
        xf = np.geomspace(max(lo, x.min()), hi, n_curve)
    else:
        xf = np.linspace(lo, hi, n_curve)
    return FitResult(model, {k: float(v) for k, v in params.items()}, 1 - sse / sst, int(x.size), xf, f(xf))


KEY_PARAMS = {"exp": ("tau",), "saturation": ("tau",), "double_exp": ("tau1", "tau2"), "linear": ("b",),
              "power": ("b",), "gauss": ("xc", "FWHM"), "normal": ("mean", "sd")}


def normal_curve(values, edges, norm: str = "count", n_curve: int = 300) -> FitResult:
    """Origin's histogram 'Distribution curve: Normal': mean and standard deviation of the values, the curve
    scaled to the histogram (counts, % or fraction per bin). r2 compares the curve with the bar heights."""
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    if v.size < 3:
        raise ValueError(f"normal curve needs at least 3 values (got {v.size})")
    mean, sd = float(v.mean()), float(v.std(ddof=1))
    if sd <= 0:
        raise ValueError("all values are equal")
    edges = np.asarray(edges, float)
    width = float(np.median(np.diff(edges)))
    scale = {"count": v.size * width, "percent": 100.0 * width, "fraction": width}[norm]
    lo, hi = min(edges[0], mean - 4 * sd), max(edges[-1], mean + 4 * sd)
    xf = np.linspace(lo, hi, n_curve)
    pdf = lambda t: np.exp(-((t - mean) ** 2) / (2 * sd * sd)) / (sd * math.sqrt(2 * math.pi))  # noqa: E731
    counts, _ = np.histogram(v, bins=edges)
    h = counts * (scale / (v.size * width))
    centres = (edges[:-1] + edges[1:]) / 2
    sst = float(np.sum((h - h.mean()) ** 2)) or 1e-300
    r2 = 1 - float(np.sum((h - scale * pdf(centres)) ** 2)) / sst
    return FitResult("normal", {"mean": mean, "sd": sd}, r2, int(v.size), xf, scale * pdf(xf))


def format_params(res: FitResult, x_unit: str = "", digits: int = 3, key_only: bool = False) -> list[str]:
    """Lines for the figure, e.g. 'τ1 = 12.3 ms'. Time constants carry the x unit. key_only: the numbers
    papers quote (τ; τ1 and τ2; slope; exponent); the full set stays in the Checks table."""
    if res.model == "normal":                 # Origin's text: "Mean: 49.9 %" / "Standard deviation: 7.2 %"
        u = f" {x_unit}" if x_unit else ""
        return [f"Mean: {res.params['mean']:.{digits}g}{u}", f"Standard deviation: {res.params['sd']:.{digits - 1}g}{u}"]
    names = {"tau": "τ", "tau1": "τ_{1}", "tau2": "τ_{2}", "A1": "A_{1}", "A2": "A_{2}", "y0": "y_{0}",
             "xc": "x_{c}"}
    if res.model in ("linear", "power"):
        names["b"] = "slope" if res.model == "linear" else "exponent"
    out = []
    for k, v in res.params.items():
        if key_only and k not in KEY_PARAMS[res.model]:
            continue
        unit = f" {x_unit}" if ((k.startswith("tau") or k in ("xc", "w", "FWHM")) and x_unit) else ""
        out.append(f"{names.get(k, k)} = {v:.{digits}g}{unit}")
    return out
