"""Graph module core: spec + tables -> matplotlib Figure (draw). The same drawing feeds the GUI preview and
every export (brief 3.3). Files are read by the input module; ncdlplot.pipeline.render joins the two."""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import matplotlib
import numpy as np
import pandas as pd
from matplotlib.backends.backend_agg import FigureCanvasAgg
# savefig(format="svg"/"pdf") imports these lazily, so PyInstaller left them out and Export failed in the
# Windows build ("No module named matplotlib.backends.backend_svg"); importing them here bundles them.
import matplotlib.backends.backend_pdf  # noqa: F401,E402
import matplotlib.backends.backend_svg  # noqa: F401,E402
from matplotlib.figure import Figure
from matplotlib.legend import Legend as MplLegend
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from matplotlib.ticker import FixedFormatter, FixedLocator, NullFormatter

from . import fits as F
from . import layout, theme
from . import ticks as T
from ..common.tables import categories, is_categorical, row_mask  # noqa: F401  (re-exported)
from .markup import to_mathtext
from .spec import Axis, FigureSpec, LegendEntry, Series

LOCS = ["upper left", "upper right", "lower right", "lower left", "upper center",
        "lower center", "center left", "center right", "center"]


@dataclass
class RenderResult:
    fig: Figure
    ax: object
    spec: FigureSpec
    ax2: object = None
    frame_mm: tuple[float, float] = (0.0, 0.0)
    canvas_mm: tuple[float, float] = (0.0, 0.0)
    warnings: list[str] = field(default_factory=list)
    tick_labels: dict = field(default_factory=dict)
    limits: dict = field(default_factory=dict)
    overlaps: list[str] = field(default_factory=list)
    fits: list[dict] = field(default_factory=list)      # B-014: model, params, R², per fitted series
    legends_mm: list[tuple] = field(default_factory=list)  # (x, y, w, h) of each legend, mm from the frame's top-left


# ---------------------------------------------------------------- data
def _grow(m: np.ndarray) -> np.ndarray:
    """R-DATA-04: extend a segment by one point on each side so pieces join."""
    g = m.copy()
    g[1:] |= m[:-1]
    g[:-1] |= m[1:]
    return g


def series_xy(s: Series, df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    for col in (s.x, s.y):
        if col not in df.columns:
            raise KeyError(f"Column '{col}' not found. Available: {list(df.columns)}")
    keep = row_mask(df, s.where)
    if is_categorical(df, s.x):
        cats = categories(df, s.x)
        pos = df[s.x].map(lambda v: cats.index(str(v)) if pd.notna(v) else np.nan)
        x = pos.to_numpy(dtype=float)[keep]
    else:
        x = df[s.x].to_numpy(dtype=float)[keep] * s.x_factor
    y = df[s.y].to_numpy(dtype=float)[keep] * s.y_factor
    if s.abs_y:
        y = np.abs(y)
    return x, y, keep


# ---------------------------------------------------------------- styles
def mpl_linestyle(style):
    if style in (None, "solid"):
        return "-"
    if style == "none":
        return "None"
    if isinstance(style, str):
        return (0, theme.DASHES[style])
    return (0, tuple(style))


def _marker_kw(color, marker, size, mew, fill, edge=None):
    kw = dict(marker=marker if marker != "none" else "None", markersize=size, markeredgewidth=mew,
              markeredgecolor=edge or color)
    if marker in ("+", "x"):
        kw["markerfacecolor"] = color
    elif fill == "white":
        kw["markerfacecolor"] = "white"
    elif fill == "filled":
        kw["markerfacecolor"] = color
    else:
        kw["markerfacecolor"] = "none"
    return kw


def _sizes(item, k):
    lw = item.line_width if item.line_width is not None else theme.AT15["line_w"] * k
    ms = item.marker_size if item.marker_size is not None else theme.AT15["marker_size"] * k
    mew = item.marker_edge_width if item.marker_edge_width is not None else theme.AT15["marker_edge"] * k
    return lw, ms, mew


def _bar_kw(item, k) -> dict:
    """Filled bars: colour face with a black outline; white bars: coloured outline (R-DATA style).
    Boxes (O-002): filled = light tint of the colour with a colour outline, so the median line shows."""
    ew = item.line_width if item.line_width is not None else theme.AT15["ref_w"] * k
    if item.kind == "box":
        lw = max(ew, theme.AT15["marker_edge"] * k * 0.8)
        if item.marker_fill == "filled":
            return dict(facecolor=_lighter(item.color), edgecolor=item.color, linewidth=lw)
        return dict(facecolor="white" if item.marker_fill == "white" else "none", edgecolor=item.color, linewidth=lw)
    if item.marker_fill == "filled":
        return dict(facecolor=item.color, edgecolor="#000000", linewidth=ew)
    if item.marker_fill == "white":
        return dict(facecolor="white", edgecolor=item.color, linewidth=max(ew, theme.AT15["marker_edge"] * k))
    return dict(facecolor="none", edgecolor=item.color, linewidth=max(ew, theme.AT15["marker_edge"] * k))


def legend_handle(item, k):
    lw, ms, mew = _sizes(item, k)
    if item.kind in ("bar", "box"):
        return Patch(**_bar_kw(item, k))
    if item.kind == "scatter":
        return Line2D([], [], ls="None", **_marker_kw(item.color, item.marker, ms, mew, item.marker_fill,
                                                      getattr(item, "marker_edge_color", None)))
    if item.kind == "line":
        return Line2D([], [], ls=mpl_linestyle(item.line_style), lw=lw, color=item.color, marker="None")
    return Line2D([], [], ls=mpl_linestyle(item.line_style), lw=lw, color=item.color,
                  **_marker_kw(item.color, item.marker, ms, mew, item.marker_fill,
                               getattr(item, "marker_edge_color", None)))


def auto_entries(spec: FigureSpec) -> list[LegendEntry]:
    """Series with a label, in order. Series sharing a label merge into one line+symbol entry."""
    entries: dict[str, dict] = {}
    for s in spec.series:
        if not s.label or not s.visible:
            continue
        e = entries.setdefault(s.label, {"label": s.label, "color": s.color, "has_line": False, "has_mark": False})
        if s.kind in ("bar", "box"):
            e.update(bar=s.kind, marker_fill=s.marker_fill, line_width=s.line_width, color=s.color)
            continue
        if s.kind in ("line", "line+symbol"):
            e.update(has_line=True, line_style=s.line_style if not s.segments else s.segments[0].line_style,
                     line_width=s.line_width)
            e.setdefault("color", s.color)
        if s.kind in ("scatter", "line+symbol"):
            e.update(has_mark=True, marker=s.marker, marker_size=s.marker_size,
                     marker_edge_width=s.marker_edge_width, marker_fill=s.marker_fill, color=s.color,
                     marker_edge_color=s.marker_edge_color)
    out = []
    for e in entries.values():
        kind = "line+symbol" if e["has_line"] and e["has_mark"] else ("line" if e["has_line"] else "scatter")
        bar = e.pop("bar", False)
        if bar:
            kind = bar
        kw = {k: v for k, v in e.items() if k in LegendEntry.model_fields and v is not None}
        out.append(LegendEntry(kind=kind, **kw))
    return out


def pick_entries(entries: list[LegendEntry], hide=(), order=()) -> list[LegendEntry]:
    """O-026: drop the hidden labels, then sort by `order` (labels not in it keep their place after it).
    Labels in `hide` / `order` that no entry has are ignored."""
    rank, hidden = {lab: i for i, lab in enumerate(order)}, set(hide)
    kept = [e for e in entries if e.label not in hidden]
    return sorted(kept, key=lambda e: rank.get(e.label, len(rank)))


def axis_absolute(spec: FigureSpec, s: Series, df, x, y):
    """F-011: an axis-level |value| switch overrides the series' own abs_y."""
    yaxis = spec.y2 if (s.axis == "right" and spec.y2 is not None) else spec.y
    if yaxis.absolute is not None:
        raw = df[s.y].to_numpy(dtype=float)[row_mask(df, s.where)] * s.y_factor
        y = np.abs(raw) if yaxis.absolute else raw
    if spec.x.absolute:
        x = np.abs(x)
    return x, y


# ---------------------------------------------------------------- sweep arrows
def sweep_branches(x: np.ndarray) -> list[tuple[int, int]]:
    """Index ranges [i0, i1] of monotonic runs of x (a round trip has 2 or more)."""
    d = np.diff(x)
    sgn = np.sign(d)
    for i in range(1, len(sgn)):          # flat steps belong to the run before them
        if sgn[i] == 0:
            sgn[i] = sgn[i - 1]
    out, start = [], 0
    for i in range(1, len(sgn)):
        if sgn[i] != 0 and sgn[i - 1] != 0 and sgn[i] != sgn[i - 1]:
            out.append((start, i))
            start = i
    out.append((start, len(x) - 1))
    # memristor-style sweeps start at 0 V: each leg 0 -> +V -> 0 -> -V -> 0 gets its own arrow
    span = np.nanmax(np.abs(x)) if len(x) else 0
    if span and abs(x[0]) <= 1e-6 * span:
        legs = []
        for a, b in out:
            # cut where the leg passes through 0 V (on a point, or between two points)
            cut = [i for i in range(a + 1, b) if abs(x[i]) <= 1e-6 * span or x[i] * x[i + 1] < 0]
            prev = a
            for i in cut:
                legs.append((prev, i))
                prev = i
            legs.append((prev, b))
        out = legs
    return [(a, b) for a, b in out if b - a >= 3]


def draw_sweep_arrows(ax, x, y, color, lw, k) -> int:
    """Arrowheads on the line, 45 % of the way along each branch's x span (forward and backward
    branches therefore never get their heads on top of each other)."""
    branches = sweep_branches(x)
    if len(branches) < 2:
        return 0
    n = 0
    for a, b in branches:
        xs, ys = x[a:b + 1], y[a:b + 1]
        ok = np.isfinite(xs) & np.isfinite(ys)
        if ax.get_yscale() == "log":
            ok &= ys > 0
        if ok.sum() < 4:
            continue
        xs, ys = xs[ok], ys[ok]
        target = xs[0] + 0.45 * (xs[-1] - xs[0])
        i = int(np.argmin(np.abs(xs - target)))
        P = ax.transData.transform(np.column_stack([xs, ys]))
        # direction = median of the small steps around the point: noise or a switching jump
        # next to it cannot flip the arrow
        step = max(4, len(P) // 12)
        i0, i1 = max(i - step // 2, 0), min(i + step // 2 + 1, len(P) - 1)
        seg = np.diff(P[i0:i1 + 1], axis=0)
        seg = seg[np.hypot(seg[:, 0], seg[:, 1]) > 0]
        if not len(seg):
            continue
        d = np.median(seg / np.hypot(seg[:, 0], seg[:, 1])[:, None], axis=0)
        norm = np.hypot(*d)
        if norm == 0:
            continue
        d /= norm
        half = 5.5 * k * ax.figure.dpi / 72.0          # half arrow length, display px
        inv = ax.transData.inverted()
        p0, p1 = inv.transform(P[i] - d * half), inv.transform(P[i] + d * half)
        ax.annotate("", xy=p1, xytext=p0, xycoords="data", zorder=4.5,
                    arrowprops=dict(arrowstyle="-|>,head_length=0.55,head_width=0.3", color=color, lw=lw,
                                    shrinkA=0, shrinkB=0, mutation_scale=11 * k))
        n += 1
    return n


# ---------------------------------------------------------------- axes
def _setup_auto_ends(a: Axis, data_lo: float, data_hi: float, positive_lo: float) -> tuple[float, float]:
    """The range the axis would get with no range set (for the end the user left empty)."""
    if a.scale == "log":
        if not math.isfinite(positive_lo):
            return 1e-3, 1.0
        return T.log_range(positive_lo, data_hi)
    if a.scale == "probability":
        return T.prob_range(data_lo, data_hi) if math.isfinite(data_lo) else (1.0, 99.0)
    if a.scale in ("ln", "log2"):
        if not math.isfinite(positive_lo):
            return 1.0, 8.0
        return T.base_range(positive_lo, data_hi, math.e if a.scale == "ln" else 2.0)
    if not (math.isfinite(data_lo) and math.isfinite(data_hi)):
        return 0.0, 1.0
    lo, hi, _ = T.nice_range(data_lo, data_hi)
    return lo, hi


def _setup_axis(ax, which: str, a: Axis, data_lo: float, data_hi: float, positive_lo: float, warns: list,
                headroom: bool = False):
    axis = ax.xaxis if which == "x" else ax.yaxis
    set_scale = ax.set_xscale if which == "x" else ax.set_yscale
    set_lim = ax.set_xlim if which == "x" else ax.set_ylim
    if a.range and (a.range[0] is None or a.range[1] is None):
        auto = _setup_auto_ends(a, data_lo, data_hi, positive_lo)    # F-029: the other end stays automatic
        a = a.model_copy(update={"range": (a.range[0] if a.range[0] is not None else auto[0],
                                           a.range[1] if a.range[1] is not None else auto[1])})
    if a.scale == "reciprocal":
        lo_, hi_ = a.range if a.range else (data_lo, data_hi)
        if not (math.isfinite(lo_) and math.isfinite(hi_)) or lo_ * hi_ <= 0:
            warns.append(f"{which}: 1/x axis needs data on one side of zero; using linear")
            a = a.model_copy(update={"scale": "linear"})
    if a.scale in ("ln", "log2"):           # O-016: natural log / log2 axes, ticks at whole powers
        base = math.e if a.scale == "ln" else 2.0
        set_scale("log", base=base)
        if a.range:
            lo, hi = a.range
        elif math.isfinite(positive_lo):
            lo, hi = T.base_range(positive_lo, data_hi, base)
        else:
            lo, hi = 1.0, 8.0
            warns.append(f"{which}: no positive data for log scale")
        lo = lo if lo > 0 else 1e-12
        majors = T.base_majors(lo, hi, base)
        minors = []
        labels = [T.format_base(v, base) for v in majors]
    elif a.scale == "log":
        set_scale("log")
        if a.range:
            lo, hi = a.range
        else:
            if not math.isfinite(positive_lo):
                positive_lo, data_hi = 1e-3, 1.0
                warns.append(f"{which}: no positive data for log scale")
            lo, hi = T.log_range(positive_lo, data_hi)
        if lo <= 0:
            warns.append(f"{which}: log range must be > 0; using 1e-12")
            lo = 1e-12
        span_dec = math.log10(hi / lo)
        every = max(1, int(round(a.major))) if a.major else (1 if span_dec <= 8 else 2)   # F-029: decades
        majors = T.log_majors(lo, hi, every)
        minors = T.log_minors(lo, hi) if span_dec <= 8 else []
        if every > 1 and span_dec <= 8:       # decades without a label get a minor tick
            minors = sorted(set(minors) | (set(T.log_majors(lo, hi, 1)) - set(majors)))
        fmt = {"sci": T.format_sci, "decimal": T.format_decimal_any}.get(a.format)
        labels = [fmt(v, a.decimals) if fmt else T.format_log(v) for v in majors]
        step = None
    elif a.scale == "probability":      # O-016: Origin's Probability axis - % on a normal-quantile scale
        set_scale("function", functions=(lambda p: T.norm_ppf(np.asarray(p) / 100.0),
                                         lambda z: 100.0 * T.norm_cdf(z)))
        auto = T.prob_range(data_lo, data_hi) if math.isfinite(data_lo) else (1.0, 99.0)
        lo, hi = a.range if a.range else auto
        lo = auto[0] if lo <= 0 else lo           # 0 % and 100 % are at infinity on this axis (CDF default 0-100)
        hi = auto[1] if hi >= 100 else hi
        every = [t for t in T.PROB_TICKS if lo - 1e-9 <= t <= hi + 1e-9]
        wide = lo < 1 or hi > 99                  # labels would crowd: keep 1-10-50-90-99, the rest as minor ticks
        majors = [t for t in every if not wide or t in T.PROB_WIDE]
        minors = [t for t in every if t not in majors]
        labels = [T.format_prob(v) for v in majors]
    else:
        if a.range:
            lo, hi = a.range
            step = a.major or T.nice_step(abs(hi - lo))
        else:
            lo, hi, step = T.nice_range(data_lo, data_hi)
            if headroom:  # B-007: a curve must not run along the frame line (zero baseline is fine)
                span = hi - lo
                tight_hi = data_hi > 0 and hi - data_hi < 0.015 * span
                tight_lo = data_lo < 0 and data_lo - lo < 0.015 * span
                if tight_hi or tight_lo:
                    lo, hi, step = T.nice_range(data_lo - 0.04 * span * tight_lo, data_hi + 0.04 * span * tight_hi)
            if a.major:
                step = a.major
                lo = math.floor(lo / step + T.EPS) * step
                hi = math.ceil(hi / step - T.EPS) * step
        majors = T.linear_majors(lo, hi, step, a.first_major)
        n_minor = 1 if a.minor is None else a.minor
        minors = T.linear_minors(lo, hi, step, n_minor, first=majors[0] if majors else None)
        dec = a.decimals if a.decimals is not None else T.decimals_for(majors, step)
        if a.format == "sci":
            labels = [T.format_sci(v, a.decimals) for v in majors]
        elif a.format == "pow10":
            labels = [T.format_pow10(v, a.decimals) for v in majors]
        else:
            labels = [T.format_linear(v, dec) for v in majors]
        if a.scale == "reciprocal":         # O-016: positions by 1/x, numbers stay x (e.g. T on an Arrhenius plot)
            set_scale("function", functions=(T.recip, T.recip))
            if lo * hi <= 0:                # a nice range reached 0 (= infinity here): stop at the data
                if hi > 0:
                    lo = max([v for v in majors if 0 < v <= data_lo] or [data_lo])
                else:
                    hi = min([v for v in majors if data_hi <= v < 0] or [data_hi])
                majors = [v for v in majors if lo - T.EPS <= v <= hi + T.EPS]
                labels = [T.format_linear(v, dec) for v in majors]
                minors = [v for v in minors if lo <= v <= hi]
            keep = T.thin_on_reciprocal(majors, lo, hi)
            labels = [lab for v, lab in zip(majors, labels) if v in keep]
            minors = sorted(set(minors) | (set(majors) - set(keep)))
            minors = [v for v in minors if v != 0]
            majors = keep
    if a.ticks:                             # UI-01: custom positions (and texts), like Origin's tick dialog
        pairs = [(v, a.tick_texts[i] if a.tick_texts and i < len(a.tick_texts) else None)
                 for i, v in enumerate(a.ticks)]
        pairs = [(v, t) for v, t in pairs if min(lo, hi) - T.EPS <= v <= max(lo, hi) + T.EPS]
        fmt_old = dict(zip(majors, labels))
        majors = [v for v, _ in pairs]
        labels = [to_mathtext(t) if t is not None else fmt_old.get(v, T.format_decimal_any(v)) for v, t in pairs]
        minors = [] if a.tick_texts else minors
    elif a.tick_texts:
        labels = [to_mathtext(a.tick_texts[i]) if i < len(a.tick_texts) else lab for i, lab in enumerate(labels)]
    set_lim((hi, lo) if a.reverse else (lo, hi))
    axis.set_major_locator(FixedLocator(majors))
    axis.set_major_formatter(FixedFormatter(labels if a.tick_labels else [""] * len(majors)))
    axis.set_minor_locator(FixedLocator(minors))
    axis.set_minor_formatter(NullFormatter())
    if which == "x":
        ax.set_xlabel(to_mathtext(a.title))
    else:
        ax.set_ylabel(to_mathtext(a.title))
    return (lo, hi), list(zip(majors, labels if a.tick_labels else [""] * len(majors)))


def _setup_category_axis(ax, a: Axis, cats: list[str]):
    """B-012: one major tick per category, labelled with its name; no minor ticks."""
    lo, hi = a.range if a.range else (-0.5, len(cats) - 0.5)
    majors = list(range(len(cats)))
    labels = [to_mathtext(c) for c in cats] if a.tick_labels else [""] * len(cats)
    ax.set_xlim((hi, lo) if a.reverse else (lo, hi))
    ax.xaxis.set_major_locator(FixedLocator(majors))
    ax.xaxis.set_major_formatter(FixedFormatter(labels))
    ax.xaxis.set_minor_locator(FixedLocator([]))
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.set_xlabel(to_mathtext(a.title))
    return (lo, hi), list(zip(majors, labels))


def _wrap2(label: str) -> str:
    """Two lines, broken at the space nearest the middle."""
    sp = [i for i, ch in enumerate(label) if ch == " "]
    if not sp:
        return label
    i = min(sp, key=lambda j: abs(j - len(label) / 2))
    return label[:i] + "\n" + label[i + 1:]


def _labels_overlap(fig, ax, gap_px: float = 2.0) -> bool:
    r = fig.canvas.get_renderer()
    boxes = sorted((t.get_window_extent(r) for t in ax.xaxis.get_ticklabels() if t.get_text()),
                   key=lambda b: b.x0)
    return any(b.x0 < a.x1 + gap_px for a, b in zip(boxes, boxes[1:]))


def _fit_category_labels(fig, ax, cats: list[str]) -> bool:
    """B-012: overlapping category names are wrapped onto two lines, then tilted 45 degrees."""
    if not _labels_overlap(fig, ax):
        return False
    ax.xaxis.set_major_formatter(FixedFormatter([to_mathtext(_wrap2(c)) for c in cats]))
    for t in ax.xaxis.get_ticklabels():
        t.set_linespacing(1.0)
    if _labels_overlap(fig, ax):
        ax.xaxis.set_major_formatter(FixedFormatter([to_mathtext(c) for c in cats]))
        for t in ax.xaxis.get_ticklabels():
            t.set_rotation(45)
            t.set_ha("right")
            t.set_rotation_mode("anchor")
    return True


def _tag_series(pending) -> None:
    if pending:
        si, target, before = pending
        for c in target.get_children():
            if id(c) not in before:
                c._ncdl_series = si


def _axis_ticks(a, ax_spec: Axis, which: str, is_right: bool, twin: bool, spec: FigureSpec, fs) -> None:
    """UI-01: per-axis direction, opposite-side ticks/numbers, number size/rotation, grid lines."""
    if ax_spec.tick_dir:
        a.tick_params(axis=which, which="both", direction=ax_spec.tick_dir)
    if ax_spec.opposite != "none" and not is_right and not (which == "y" and twin):
        nums = ax_spec.opposite == "ticks+numbers" and ax_spec.tick_labels
        if which == "x":
            a.tick_params(axis="x", which="both", top=True, labeltop=nums)
        else:
            a.tick_params(axis="y", which="both", right=True, labelright=nums)
    if ax_spec.label_size:
        a.tick_params(axis=which, which="major", labelsize=ax_spec.label_size)
    if ax_spec.label_rotation:
        a.tick_params(axis=which, which="major", labelrotation=ax_spec.label_rotation)
        for lab in (a.get_xticklabels() if which == "x" else a.get_yticklabels()):
            if which == "x":
                lab.set_ha("right" if ax_spec.label_rotation > 0 else "left" if ax_spec.label_rotation < 0 else "center")
    if ax_spec.grid != "none":
        kw = dict(color="#bfbfbf", linestyle=(0, (3, 2)), linewidth=0.5, zorder=0)
        a.grid(True, axis=which, which="major", **kw)
        if ax_spec.grid == "both":
            a.grid(True, axis=which, which="minor", **{**kw, "linewidth": 0.35, "color": "#dddddd"})
        a.set_axisbelow(True)


_MATH_RE = re.compile(r"(?<!\\)\$(.+?)(?<!\\)\$")


def _math_weight(text: str, bold: bool) -> str:
    """UI-05: mathtext ignores the text's weight (the theme's math font is bold), so '$V_{G}$' becomes
    '$\\mathregular{V_{G}}$' (the text's own regular font) or '$\\mathbf{V_{G}}$'. Applying it twice is harmless."""
    cmd = "\\mathbf{" if bold else "\\mathregular{"
    return _MATH_RE.sub(lambda m: m.group(0) if m.group(1).startswith(cmd) else f"${cmd}{m.group(1)}}}$", text)


def _tick_weight(axis, bold: bool) -> None:
    """UI-05: tick numbers bold / regular (new ticks copy the first tick's font, so later ticks follow)."""
    f = axis.get_major_formatter()
    if isinstance(f, FixedFormatter):
        f.seq = [_math_weight(t, bold) for t in f.seq]
    for t in axis.get_major_ticks():
        t.label1.set_fontweight("bold" if bold else "normal")
        t.label2.set_fontweight("bold" if bold else "normal")


def _axis_fonts(a, ax_spec: Axis, which: str) -> None:
    """UI-05: per-axis title size / bold and number bold; None = the theme (no change)."""
    axis = a.xaxis if which == "x" else a.yaxis
    if ax_spec.title_size:
        axis.label.set_fontsize(ax_spec.title_size)
    if ax_spec.title_bold is not None:
        axis.label.set_fontweight("bold" if ax_spec.title_bold else "normal")
        axis.label.set_text(_math_weight(axis.label.get_text(), ax_spec.title_bold))
    if ax_spec.label_bold is not None:
        _tick_weight(axis, ax_spec.label_bold)


def apply_frame_style(ax, ax2, spec: FigureSpec, k: float) -> None:
    """F-003: frame line width/colour, tick length/width/direction, per-axis colour."""
    fs = spec.frame
    lw = fs.line_width if fs.line_width is not None else theme.AT15["frame_lw"] * k
    tw = fs.tick_width if fs.tick_width is not None else lw
    mw = tw * theme.AT15["minor_w"] / theme.AT15["major_w"]         # R-AXIS-03 ratio 1.2 : 1.5
    ml = fs.major_len if fs.major_len is not None else theme.AT15["major_len"] * k
    nl = fs.minor_len if fs.minor_len is not None else theme.AT15["minor_len"] * k
    for a in (ax, ax2):
        if a is None:
            continue
        for sp in a.spines.values():
            sp.set_visible(True)                                    # R-AXIS-01
            sp.set_linewidth(lw)
            sp.set_edgecolor(fs.color)
        a.tick_params(which="major", length=ml, width=tw, direction=fs.tick_dir, color=fs.color)
        a.tick_params(which="minor", length=nl, width=mw, direction=fs.tick_dir, color=fs.color)
    for a, axis_spec, which in ((ax, spec.x, "x"), (ax, spec.y, "y"), (ax2, spec.y2, "y")):
        if a is None or axis_spec is None:
            continue
        _axis_ticks(a, axis_spec, which, a is ax2, ax2 is not None, spec, fs)
        _axis_fonts(a, axis_spec, which)
        if not axis_spec.color:
            continue
        c = axis_spec.color
        a.tick_params(axis=which, which="both", labelcolor=c, color=c)
        (a.xaxis if which == "x" else a.yaxis).label.set_color(c)


# ---------------------------------------------------------------- main
def draw(spec: FigureSpec, tables: dict[str, pd.DataFrame]) -> RenderResult:
    """The graph module: figure spec + the tables it names (spec.data keys) -> a drawn figure.
    No file is read here; ncdlplot.pipeline loads the tables (input module) and calls this."""
    base = spec.size.base_pt
    k = theme.scale(base, spec.size.scale_lines_with_base)
    matplotlib.rcParams.update(theme.rc_params(base, spec.size.scale_lines_with_base))

    fig = Figure()
    FigureCanvasAgg(fig)
    ax = fig.add_axes((0.2, 0.2, 0.6, 0.6))
    res = RenderResult(fig=fig, ax=ax, spec=spec)
    fam, fallback = theme.font_family()
    if fallback:
        res.warnings.append(f"Arial Bold not installed: using {fam} Bold (R-FONT-01)")
    res.warnings.extend(spec.notes)

    if spec.heatmap is not None:
        return _render_heatmap(spec, tables, fig, ax, res, base, k)

    # B-005: series with axis="right" go on a twin axis sharing x
    ax2 = ax.twinx() if any(s.visible and s.axis == "right" for s in spec.series) else None
    res.ax2 = ax2
    xs, ys, ys2, scatter_artists = [], [], [], []
    bars = [i for i, s in enumerate(spec.series) if s.visible and s.kind == "bar" and s.stat != "hist"]
    cats: list[str] = []
    for s in spec.series:   # O-002: one box per column -> the column names are the categories
        if s.visible and s.kind == "box" and s.box_group == "series" and (s.label or s.y) not in cats:
            cats.append(s.label or s.y)
    for s in spec.series:   # B-012: one category axis shared by every series with a text X column
        if s.visible and s.kind == "box" and s.box_group == "series":
            continue
        if s.visible and s.stat == "none" and is_categorical(tables[s.data], s.x):
            cats += [c for c in categories(tables[s.data], s.x) if c not in cats]
    pending = None                          # UI-02: artists of each series carry its index (click to edit)
    for si, s in enumerate(spec.series):
        _tag_series(pending)
        pending = None
        if not s.visible:
            continue
        target = ax2 if (ax2 is not None and s.axis == "right") else ax
        pending = (si, target, {id(c) for c in target.get_children()})
        x, y, _ = series_xy(s, tables[s.data])
        x, y = axis_absolute(spec, s, tables[s.data], x, y)
        if s.y_offset and s.stat == "none":
            y = y + s.y_offset
        lw, ms, mew = _sizes(s, k)
        mk = _marker_kw(s.color, s.marker, ms, mew, s.marker_fill, s.marker_edge_color)
        if s.stat == "cdf":    # B-015: sorted values vs cumulative probability (%), Hazen positions
            v = np.sort(y[np.isfinite(y)])
            x, y = v, (np.arange(1, v.size + 1) - 0.5) / max(v.size, 1) * 100
        elif s.stat == "hist":
            v = y[np.isfinite(y)]
            if spec.x.scale == "log":
                v = v[v > 0]
                edges = np.geomspace(v.min(), v.max(), (s.bins or 20) + 1) if v.size else np.array([1.0, 10.0])
            else:
                edges = np.histogram_bin_edges(v, bins=s.bins or "auto") if v.size else np.array([0.0, 1.0])
            counts, edges = np.histogram(v, bins=edges)
            counts = counts.astype(float) * {"count": 1.0, "percent": 100.0 / max(v.size, 1),
                                             "fraction": 1.0 / max(v.size, 1)}[s.hist_norm]
            for r in target.bar(edges[:-1], counts, width=np.diff(edges), align="edge",
                                zorder=s.z if s.z is not None else 2.5, **_bar_kw(s, k)):
                r.set_gid("ncdl-bar")
            xs.append(edges)
            (ys2 if target is ax2 else ys).append(np.append(counts, 0.0))
            if s.fit == "gauss" and v.size:       # O-001: normal distribution curve over the bars
                try:
                    r = F.normal_curve(v, edges, s.hist_norm)
                    target.plot(r.xfit, r.yfit, color=_darker(s.color), lw=lw, zorder=4.5)
                    (ys2 if target is ax2 else ys).append(r.yfit)
                    res.fits.append(dict(series=si, label=s.label or s.y, color=_darker(s.color), model=r.model,
                                         params=r.params, r2=r.r2, n=r.n, equation=r.equation, text=s.fit_text))
                except ValueError as e:
                    res.warnings.append(f"normal curve of '{s.label or s.y}': {e}")
            elif s.fit:
                res.warnings.append(f"'{s.fit}' fit is not used on a histogram; choose Gauss (normal curve)")
            continue
        if cats and is_categorical(tables[s.data], s.x) and s.stat == "none":   # shared category axis
            own = categories(tables[s.data], s.x)
            x = np.array([cats.index(own[int(v)]) if np.isfinite(v) else np.nan for v in x])
        if s.kind == "box":   # O-002
            pos_vals = _box_groups(s, x, y, cats)
            if not pos_vals:
                res.warnings.append(f"box of '{s.label or s.y}': no values")
                continue
            xb, yb = _draw_boxes(target, s, si, pos_vals, k, ms, lw)
            xs.append(xb)
            (ys2 if target is ax2 else ys).append(yb)
            continue
        if s.kind == "bar":   # grouped side by side when several bar series share the x positions
            ux = np.unique(x[np.isfinite(x)])
            spacing = float(np.min(np.diff(ux))) if ux.size > 1 else 1.0
            w = s.bar_width * spacing / len(bars)
            off = (bars.index(si) - (len(bars) - 1) / 2) * w
            ok = np.isfinite(x) & np.isfinite(y)
            for r in target.bar(x[ok] + off, y[ok], width=w, align="center",
                                zorder=s.z if s.z is not None else 2.5, **_bar_kw(s, k)):
                r.set_gid("ncdl-bar")   # legend placement treats bars as data (shades are not)
            xs.append(np.concatenate([x[ok] + off - w / 2, x[ok] + off + w / 2]))
            eb = _draw_errors(target, s, tables[s.data], x + off, y, k, ms)
            yb = y[ok] if eb is None else np.concatenate([y[ok], eb])
            if not ((spec.y2 if target is ax2 else spec.y) or Axis()).scale == "log":
                yb = np.append(yb, 0.0)          # bars start at zero: the axis must show it
            (ys2 if target is ax2 else ys).append(yb)
            if s.fit:
                _draw_fit(target, s, si, x, y, lw, res)
            continue
        if s.kind == "scatter":
            scatter_artists += [(ln, target) for ln in target.plot(
                x[:: s.every], y[:: s.every], ls="None", zorder=s.z if s.z is not None else 4, **mk)]
        elif s.kind == "line":
            z = s.z if s.z is not None else 3
            if s.segments:
                df = tables[s.data][row_mask(tables[s.data], s.where)]
                for seg in s.segments:
                    m = row_mask(df, seg.where)
                    if seg.join:
                        m = _grow(m)
                    target.plot(np.where(m, x, np.nan), np.where(m, y, np.nan), ls=mpl_linestyle(seg.line_style),
                                lw=lw, color=s.color, zorder=z, solid_capstyle="butt", dash_capstyle="butt")
            elif s.connect != "straight":          # O-009
                _draw_connected(target, s, x, y, lw, z, _logs(spec, target is ax2))
            else:
                target.plot(x, y, ls=mpl_linestyle(s.line_style), lw=lw, color=s.color, zorder=z,
                            solid_capstyle="butt", dash_capstyle="butt")
        elif s.connect != "straight":  # line+symbol with a spline / step line: line, then the symbols
            z = s.z if s.z is not None else 3.5
            _draw_connected(target, s, x, y, lw, z, _logs(spec, target is ax2))
            target.plot(x[:: s.every], y[:: s.every], ls="None", zorder=z, **mk)
        else:  # line+symbol: line through all points, symbols every n-th (R-DATA-02)
            target.plot(x, y, ls=mpl_linestyle(s.line_style), lw=lw, color=s.color, markevery=s.every,
                        zorder=s.z if s.z is not None else 3.5, **mk)
        xs.append(x)
        (ys2 if target is ax2 else ys).append(y)
        eb = _draw_errors(target, s, tables[s.data], x, y, k, ms)
        if eb is not None:
            (ys2 if target is ax2 else ys).append(eb)
        if s.fit:
            _draw_fit(target, s, si, x, y, lw, res)
    _tag_series(pending)

    xlo, xhi = T.finite_minmax(xs)
    ylo, yhi = T.finite_minmax(ys)
    xpos = T.finite_minmax([a[a > 0] for a in xs])[0]
    ypos = T.finite_minmax([a[a > 0] for a in ys])[0]
    if cats:
        res.limits["x"], res.tick_labels["x"] = _setup_category_axis(ax, spec.x, cats)
    else:
        res.limits["x"], res.tick_labels["x"] = _setup_axis(ax, "x", spec.x, xlo, xhi, xpos, res.warnings)
    stacked = any(s.visible and s.y_offset for s in spec.series)
    yax = spec.y
    if stacked and yax.range is None and yax.scale == "linear" and math.isfinite(ylo) and yhi > ylo:
        span = yhi - ylo          # B-013: stacked curves fill the frame; the numbers mean nothing here
        yax = yax.model_copy(update={"range": (ylo - 0.03 * span, yhi + 0.06 * span), "tick_labels": False})
    res.limits["y"], res.tick_labels["y"] = _setup_axis(ax, "y", yax, ylo, yhi, ypos, res.warnings,
                                                        headroom=True)
    if ax2 is not None:
        y2lo, y2hi = T.finite_minmax(ys2)
        y2pos = T.finite_minmax([a[a > 0] for a in ys2])[0]
        res.limits["y2"], res.tick_labels["y2"] = _setup_axis(ax2, "y", spec.y2 or Axis(), y2lo, y2hi, y2pos,
                                                              res.warnings, headroom=True)
        ax2.yaxis.set_label_position("right")
        ax.set_zorder(ax2.get_zorder() + 1)   # primary (left) data is drawn on top of the right-axis data
        ax.patch.set_visible(False)
        ax2.tick_params(which="both", left=False, right=True, labelleft=False, labelright=True,
                        top=False, bottom=False, direction="in")
        # each y axis takes the colour of its series when that side has a single colour
        for side, a in (("left", ax), ("right", ax2)):
            cols = {s.color for s in spec.series if s.visible and (s.axis == "right") == (side == "right")}
            if len(cols) == 1 and cols != {"#000000"}:
                c = cols.pop()
                a.yaxis.label.set_color(c)
                a.tick_params(axis="y", which="both", labelcolor=c)
    # symbols on the frame edge are drawn whole (Origin look); symbols outside the range are dropped
    for ln, a in scatter_artists:
        (x0, x1), (y0, y1) = sorted(a.get_xlim()), sorted(a.get_ylim())
        tx, ty = (x1 - x0) * 1e-9, (y1 - y0) * 1e-9
        xd, yd = np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)
        keep = (xd >= x0 - tx) & (xd <= x1 + tx) & (yd >= y0 - ty) & (yd <= y1 + ty)
        ln.set_data(xd[keep], yd[keep])
        ln.set_clip_on(False)
    ax.tick_params(which="both", top=False, right=False)  # R-AXIS-02 (right ticks only for a twin axis)
    apply_frame_style(ax, ax2, spec, k)
    if cats:
        ax.tick_params(axis="x", which="major", length=0)   # names sit under the bars, no tick marks
    if stacked:
        ax.tick_params(axis="y", which="both", length=0)    # offset curves: y ticks hidden (B-013)

    # R-SHADE-01: shaded regions behind everything, filled to the axis end
    for sh in spec.shades:
        lim = res.limits[sh.axis]
        a, b = sorted(sh.range)
        lo, hi = sorted(lim)
        span = hi - lo
        if abs(b - hi) < 0.02 * span and b != hi:
            res.warnings.append(f"shade end {b} snapped to axis end {hi} (R-SHADE-01)")
            b = hi
        if abs(a - lo) < 0.02 * span and a != lo:
            a = lo
        a, b = max(a, lo), min(b, hi)
        if sh.axis == "x":
            ax.axvspan(a, b, color=sh.color, lw=0, zorder=0)
        else:
            ax.axhspan(a, b, color=sh.color, lw=0, zorder=0)
        if sh.label:
            if sh.label_pos:
                pos, tr = sh.label_pos, ax.transData if sh.label_coords == "data" else ax.transAxes
            else:  # R-SHADE-02: short label inside, near the top
                ylim = sorted(res.limits["y"])
                pos = (a + 0.02 * span, ylim[1] - 0.02 * (ylim[1] - ylim[0])) if sh.axis == "x" else \
                    (sorted(res.limits["x"])[0] + 0.02 * (sorted(res.limits["x"])[1] - sorted(res.limits["x"])[0]),
                     b - 0.02 * span)
                tr = ax.transData
            ax.text(*pos, to_mathtext(sh.label), transform=tr, fontsize=theme.font_size("small", base),
                    color=theme.SHADE_LABEL_COLOR, ha="left", va="top", zorder=5)

    for r in spec.ref_lines:  # R-DATA-05
        w = r.width if r.width is not None else theme.AT15["ref_w"] * k
        f = ax.axhline if r.axis == "y" else ax.axvline
        f(r.value, color=r.color, lw=w, ls=mpl_linestyle(r.style), zorder=1)
        if r.label:               # O-003: "O1s" at the top of a peak line, "G_{0}" at the right end
            if r.axis == "x":
                ax.annotate(to_mathtext(r.label), (r.value, 1.0), xycoords=ax.get_xaxis_transform(),
                            xytext=(2, -2), textcoords="offset points", ha="left", va="top",
                            fontsize=theme.font_size("small", base), color="#000000", zorder=5)
            else:
                ax.annotate(to_mathtext(r.label), (1.0, r.value), xycoords=ax.get_yaxis_transform(),
                            xytext=(-2, 2), textcoords="offset points", ha="right", va="bottom",
                            fontsize=theme.font_size("small", base), color="#000000", zorder=5)

    placed_mm = []                # texts / arrows given in mm: re-placed once the frame has its final size
    est = layout.frame_mm_estimate(spec.size)
    for t in spec.texts:
        pos, tr = t.pos, ax.transAxes if t.coords in ("axes", "mm") else ax.transData
        if t.coords == "mm":
            pos = layout.anchor_from_mm(t.pos, est)
        art = ax.text(*pos, to_mathtext(t.text), transform=tr,
                      fontsize=theme.font_size(t.size, base), color=t.color, ha=t.ha, va=t.va,
                      linespacing=t.line_spacing if "\n" in t.text else None, zorder=5)
        if t.coords == "mm":
            placed_mm.append(("text", art, t))
    for a in spec.arrows:         # O-003
        mm = a.coords == "mm"
        cs = "axes fraction" if a.coords in ("axes", "mm") else "data"
        p0 = layout.anchor_from_mm(a.start, est) if mm else a.start
        p1 = layout.anchor_from_mm(a.end, est) if mm else a.end
        w = a.width if a.width is not None else theme.AT15["line_w"] * k * 0.6
        art = ax.annotate(to_mathtext(a.text) if a.text else "", xy=p1, xycoords=cs, xytext=p0, textcoords=cs,
                          fontsize=theme.font_size(a.size, base), color=a.color, ha="center", va="center",
                          zorder=5, annotation_clip=False,
                          arrowprops=dict(arrowstyle="-|>", color=a.color, lw=w, shrinkA=3 if a.text else 0,
                                          shrinkB=0, mutation_scale=7 + 3 * w))
        if mm:
            placed_mm.append(("arrow", art, a))

    # first layout pass: fixes the frame size so legend placement is measured at final size
    layout.place_titles(fig, ax, ax2, spec)            # R-AXIS-09: fixed title distance when the axis sets one
    layout.apply_size(fig, ax, spec.size, res)
    moved = layout.push_titles_clear(fig, ax, ax2, spec)
    if moved:                       # expected with wide labels (10^-12): not a problem, so not a warning
        layout.apply_size(fig, ax, spec.size, res)
    if cats and spec.x.tick_labels and _fit_category_labels(fig, ax, cats):
        if spec.x.label_bold is not None:         # UI-05: the fitted names are new texts
            _tick_weight(ax.xaxis, spec.x.label_bold)
        layout.apply_size(fig, ax, spec.size, res)
        res.tick_labels["x"] = [(i, t.get_text()) for i, t in enumerate(ax.xaxis.get_ticklabels())]
    for s in spec.series:  # arrows need the final frame size (lengths are physical)
        if s.visible and s.arrows == "auto" and s.kind in ("line", "line+symbol"):
            x, y, _ = series_xy(s, tables[s.data])
            draw_sweep_arrows(ax, x, y, s.color, _sizes(s, k)[0], k)
    legends = []
    if stacked:   # B-013 / R-TEXT-03: each stacked curve is named next to itself instead of in a legend
        _label_stacked(ax, spec, tables, base, res)
    for L in spec.legends:
        if not L.visible or (stacked and L.entries == "auto"):
            continue
        if L.loc == "curves":
            _label_curve_ends(fig, ax, spec, tables, base, res)
            continue
        entries = auto_entries(spec) if L.entries == "auto" else L.entries
        if not entries:
            continue
        handles = [legend_handle(e, k) for e in entries]
        labels = [to_mathtext(e.label) for e in entries]
        box = L.frame or L.fill not in (None, "none")
        kw = dict(ncol=L.ncol, frameon=box, fontsize=theme.font_size(L.size, base),
                  title=to_mathtext(L.title) if L.title else None,
                  title_fontsize=theme.font_size(L.size, base), alignment="left")
        top_ax = ax  # the left axes is the top layer (also with a twin axis)
        anchor = L.anchor
        if L.pos_mm is not None:      # exact place; re-anchored to the final frame size after layout
            loc, kw["borderaxespad"] = "upper left", 0.0
            anchor = layout.anchor_from_mm(L.pos_mm, layout.frame_mm_estimate(spec.size))
        elif L.loc == "auto" and L.anchor is None:
            loc = layout.best_legend_loc(fig, top_ax, handles, labels, kw, legends, res)
        else:
            loc = "upper left" if L.loc == "auto" else L.loc
        leg = MplLegend(top_ax, handles, labels, loc=loc, bbox_to_anchor=anchor, **kw)
        leg.set_zorder(6)
        fr = leg.get_frame()
        fr.set_edgecolor((L.frame_color or theme.FRAME_COLOR) if L.frame else "none")
        if L.fill is not None:
            fr.set_facecolor("none" if L.fill == "none" else L.fill)
        if L.frame_width is not None:
            fr.set_linewidth(L.frame_width)
        leg._ncdl_pos_mm = L.pos_mm
        top_ax.add_artist(leg)
        legends.append(leg)

    boxed = [f for f in res.fits if f.get("text")]
    if boxed:   # B-014: fit parameters in a box placed like a legend (no data, texts or legends under it)
        xunit = _unit_of(spec.x.title)
        lines, colors = [], []
        for f in boxed:
            fr = F.FitResult(f["model"], f["params"], f["r2"], f["n"])
            new = F.format_params(fr, xunit, key_only=True)
            if len(boxed) > 1 and f["label"]:
                new = [f"{f['label']}: " + new[0]] + new[1:]
            lines += new
            colors += [f["color"] if len(boxed) > 1 else theme.FRAME_COLOR] * len(new)
        handles = [Line2D([], [], ls="None", marker="None") for _ in lines]
        labels = [to_mathtext(t) for t in lines]
        kw = dict(frameon=False, fontsize=theme.font_size("legend", base), handlelength=0, handletextpad=0,
                  labelspacing=0.25, alignment="left")
        loc = layout.best_legend_loc(fig, ax, handles, labels, kw, legends, res)
        leg = MplLegend(ax, handles, labels, loc=loc, **kw)
        for t, c in zip(leg.get_texts(), colors):
            t.set_color(c)
        leg.set_zorder(6)
        ax.add_artist(leg)
        legends.append(leg)

    layout.apply_size(fig, ax, spec.size, res)
    for kind, art, item in placed_mm:
        if kind == "text":
            art.set_position(layout.anchor_from_mm(item.pos, res.frame_mm))
        else:
            art.xy = layout.anchor_from_mm(item.end, res.frame_mm)
            art.set_position(layout.anchor_from_mm(item.start, res.frame_mm))
    for leg in legends:
        if getattr(leg, "_ncdl_pos_mm", None) is not None:
            leg.set_bbox_to_anchor(layout.anchor_from_mm(leg._ncdl_pos_mm, res.frame_mm), transform=ax.transAxes)
    res.legends_mm = layout.legend_boxes_mm(fig, ax, legends)
    res.overlaps = layout.overlap_report(fig, ax, legends)
    if spec.size.mode == "canvas":
        res.warnings.extend(layout.outside_canvas(fig, [ax, ax2]))
    return res


def _label(v) -> str:
    if isinstance(v, (float, np.floating)) and np.isfinite(v) and float(v).is_integer():
        return str(int(v))
    return str(v)


def heatmap_matrix(h, df: pd.DataFrame) -> tuple[np.ndarray, list[str], list[str]]:
    cols = h.columns or [c for c in df.columns if c != h.row_labels and pd.api.types.is_numeric_dtype(df[c])]
    m = df[cols].to_numpy(dtype=float)
    rows = [_label(v) for v in df[h.row_labels]] if h.row_labels else [str(i + 1) for i in range(m.shape[0])]
    if h.normalize == "row":
        m = m / np.where(m.sum(axis=1, keepdims=True) == 0, 1, m.sum(axis=1, keepdims=True)) * 100
    elif h.normalize == "all":
        m = m / (m.sum() or 1) * 100
    names = [str(c) for c in cols]
    if all(re.fullmatch(r"col\d+", n) for n in names):     # a bare matrix (no header): columns 1, 2, 3 ...
        names = [n[3:] for n in names]
    return m, rows, names


def _thin_number_labels(labels: list[str], most: int = 12) -> list[int]:
    """Every row named when there are few; a long run of row numbers (1..48) labelled every 5 / 10 / 20."""
    if len(labels) <= most:
        return list(range(len(labels)))
    try:
        nums = [float(t) for t in labels]
    except ValueError:
        return list(range(len(labels)))
    step = next(s for s in (2, 5, 10, 20, 50, 100, 200, 500, 1000, 10 ** 9) if len(labels) / s <= most)
    return [i for i, v in enumerate(nums) if v == round(v) and round(v) % step == 0] or [0]


def _render_heatmap(spec: FigureSpec, tables, fig, ax, res: RenderResult, base: float, k: float) -> RenderResult:
    """B-019: square cells, names on both axes, optional numbers and colour bar beside the frame."""
    h = spec.heatmap
    m, rows, cols = heatmap_matrix(h, tables[h.data])
    vmin = h.vmin if h.vmin is not None else float(np.nanmin(m))
    vmax = h.vmax if h.vmax is not None else float(np.nanmax(m))
    im = ax.imshow(m, cmap=h.cmap, vmin=vmin, vmax=vmax, aspect="auto", interpolation="nearest",
                   extent=(-0.5, m.shape[1] - 0.5, m.shape[0] - 0.5, -0.5))
    # U-001: the axis settings that mean something for cells - reverse, numbers on/off, Step = every n-th name
    xl = (-0.5, m.shape[1] - 0.5)
    yl = (m.shape[0] - 0.5, -0.5)                # first row on top, as in the table
    xl = xl[::-1] if spec.x.reverse else xl
    yl = yl[::-1] if spec.y.reverse else yl
    ax.set_xlim(*xl)
    ax.set_ylim(*yl)
    for axis, labels, a in ((ax.xaxis, cols, spec.x), (ax.yaxis, rows, spec.y)):
        step = int(round(a.major)) if a.major and a.major >= 1 else None
        idx = list(range(0, len(labels), step)) if step else _thin_number_labels(labels)
        axis.set_major_locator(FixedLocator(idx))
        axis.set_major_formatter(FixedFormatter([to_mathtext(labels[i]) if a.tick_labels else "" for i in idx]))
        axis.set_minor_locator(FixedLocator([]))
    ax.set_xlabel(to_mathtext(spec.x.title))
    ax.set_ylabel(to_mathtext(spec.y.title))
    res.tick_labels = {"x": list(enumerate(cols)), "y": list(enumerate(rows))}
    res.limits = {"x": xl, "y": yl}
    apply_frame_style(ax, None, spec, k)
    ax.tick_params(which="both", top=False, right=False, length=0)   # cells need no tick marks
    if h.values:
        finite = m[np.isfinite(m)]
        dec = h.decimals if h.decimals is not None else (
            0 if finite.size and np.allclose(finite, np.round(finite)) else 1)
        cmap = matplotlib.colormaps[h.cmap]
        for (i, j), v in np.ndenumerate(m):
            if not np.isfinite(v):
                continue
            frac = (v - vmin) / ((vmax - vmin) or 1)
            r, g, b, _ = cmap(min(max(frac, 0), 1))
            dark = 0.299 * r + 0.587 * g + 0.114 * b < 0.5
            ax.text(j, i, f"{v:.{dec}f}".replace("-", "\u2212"), ha="center", va="center",
                    fontsize=theme.font_size("small", base), color="white" if dark else "black", zorder=5)
    if h.colorbar:
        cax = ax.inset_axes((1.04, 0.0, 0.05, 1.0))
        cb = fig.colorbar(im, cax=cax)
        cb.outline.set_linewidth(spec.frame.line_width or theme.AT15["frame_lw"] * k)
        cb.outline.set_edgecolor(spec.frame.color)
        cax.tick_params(which="both", direction="in", length=theme.AT15["minor_len"] * k,
                        width=theme.AT15["minor_w"] * k, labelsize=theme.font_size("tick", base) * 0.87)
        cax.tick_params(which="minor", length=0)
        if h.colorbar_title:
            cb.set_label(to_mathtext(h.colorbar_title), fontsize=theme.font_size("tick", base))
    layout.place_titles(fig, ax, None, spec)     # title gap (mm) as on other figures
    layout.apply_size(fig, ax, spec.size, res)
    res.overlaps = layout.overlap_report(fig, ax, [])
    return res


def _label_stacked(ax, spec: FigureSpec, tables, base: float, res: RenderResult) -> None:
    """Name above the flatter end of each offset curve, in the curve colour."""
    (x0, x1), (y0, y1) = sorted(ax.get_xlim()), sorted(ax.get_ylim())
    reverse = ax.get_xlim()[0] > ax.get_xlim()[1]
    for s in spec.series:
        if not (s.visible and s.label):
            continue
        x, y, _ = series_xy(s, tables[s.data])
        x, y = axis_absolute(spec, s, tables[s.data], x, y)
        y = y + s.y_offset
        ok = np.isfinite(x) & np.isfinite(y)
        x, y = x[ok], y[ok]
        if x.size < 2:
            continue
        w = 0.22 * (x1 - x0)
        left = (x >= x0) & (x <= x0 + w)
        right = (x <= x1) & (x >= x1 - w)
        peak_l = y[left].max() if left.any() else np.inf
        peak_r = y[right].max() if right.any() else np.inf
        use_left = peak_l <= peak_r
        top = min(peak_l, peak_r)
        xa = x0 + 0.02 * (x1 - x0) if use_left else x1 - 0.02 * (x1 - x0)
        ha = "left" if use_left != reverse else "right"
        ax.text(xa, top + 0.02 * (y1 - y0), to_mathtext(s.label), ha=ha, va="bottom", color=s.color,
                fontsize=theme.font_size("legend", base), zorder=5)


def _label_curve_ends(fig, ax, spec: FigureSpec, tables, base: float, res: RenderResult) -> None:
    """B-010 / R-TEXT-03: each name sits just above its own curve, as far right as possible, where it
    covers no data and no other name (searched from the right end towards the middle)."""
    r = fig.canvas.get_renderer()
    tr = ax.transData
    fb = ax.get_window_extent(r)                       # frame box in display pixels
    pts = layout.data_points_display(ax)
    size = theme.font_size("legend", base)
    gap = 0.18 * size * fig.dpi / 72
    placed = []
    for s in spec.series:
        if not (s.visible and s.label) or s.stat != "none" or s.axis == "right":
            continue
        x, y, _ = series_xy(s, tables[s.data])
        x, y = axis_absolute(spec, s, tables[s.data], x, y)
        y = y + s.y_offset
        ok = np.isfinite(x) & np.isfinite(y) & ((y > 0) if ax.get_yscale() == "log" else True)
        if not ok.any():
            continue
        d = tr.transform(np.column_stack([x[ok], y[ok]]))
        t = ax.text(0, 0, to_mathtext(s.label), ha="left", va="bottom", color=s.color, fontsize=size, zorder=5)
        bb0 = t.get_window_extent(r)
        w, h = bb0.width, bb0.height
        best = None
        for frac in np.linspace(0.985, 0.35, 40):      # right edge of the name, right to left
            xr = fb.x0 + frac * fb.width
            under = d[(d[:, 0] >= xr - w) & (d[:, 0] <= xr)]
            if not under.size:
                continue
            for yb in (under[:, 1].max() + gap, under[:, 1].min() - gap - h):   # above, else below the curve
                box = (xr - w, yb, xr, yb + h)
                if box[1] < fb.y0 + 1 or box[3] > fb.y1 - 1:
                    continue
                inside = int(np.sum((pts[:, 0] > box[0]) & (pts[:, 0] < box[2]) &
                                    (pts[:, 1] > box[1]) & (pts[:, 1] < box[3]))) if pts.size else 0
                clash = any(not (box[2] < b[0] or box[0] > b[2] or box[3] < b[1] or box[1] > b[3]) for b in placed)
                cost = inside * 10 + clash * 1000
                if best is None or cost < best[0]:
                    best = (cost, box)
                if cost == 0:
                    break
            if best is not None and best[0] == 0:
                break
        if best is None:
            t.remove()
            res.warnings.append(f"no room for the name '{s.label}' next to its curve")
            continue
        box = best[1]
        t.set_position(tr.inverted().transform((box[0], box[1])))
        placed.append(box)


def _unit_of(title: str) -> str:
    m = re.search(r"\(([^()]*)\)\s*$", title or "")
    return m.group(1) if m else ""


def _err_column(df: pd.DataFrame, s: Series, col: str | None, factor: float, n: int) -> np.ndarray | None:
    if not col or col not in df.columns:
        return None
    e = np.abs(df[col].to_numpy(dtype=float)[row_mask(df, s.where)] * factor)
    return e if e.size == n else None


def _draw_errors(target, s: Series, df: pd.DataFrame, x, y, k: float, ms: float) -> np.ndarray | None:
    """B-035 / O-007: ± error bars (y, and x when given) with caps in the series colour, or a shaded band
    y ± error around the curve; O-029: a separate minus column makes y errors asymmetric.
    Returns y - e(minus) and y + e(plus) for the axis range."""
    if s.stat != "none":
        return None
    ey = _err_column(df, s, s.yerr, s.y_factor, x.size)
    ey_lo = _err_column(df, s, s.yerr_minus, s.y_factor, x.size) if ey is not None else None   # O-029
    if ey_lo is None:
        ey_lo = ey
    ex = _err_column(df, s, s.xerr, s.x_factor, x.size)
    if ey is None and ex is None:
        return None
    w = theme.AT15["ref_w"] * k
    zero = np.zeros_like(x)
    ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(ey if ey is not None else zero) & np.isfinite(ey_lo if ey_lo is not None else zero) & \
        np.isfinite(ex if ex is not None else zero)
    bar = s.kind == "bar"      # on bars: black, drawn over the bar (a red bar with a red bar-error is invisible)
    color = theme.FRAME_COLOR if (bar and s.marker_fill == "filled") else s.color
    z = (s.z if s.z is not None else (2.5 if bar else 3)) + (0.1 if bar else -0.1)
    if s.error_style == "band" and ey is not None and not bar:
        order = np.argsort(x[ok], kind="stable") if s.kind == "scatter" else np.arange(int(ok.sum()))
        xs_, lo, hi = x[ok][order], (y - ey_lo)[ok][order], (y + ey)[ok][order]
        target.fill_between(xs_, lo, hi, color=s.color, alpha=0.22, lw=0, zorder=z - 0.5)
    else:
        cap = s.error_cap if s.error_cap is not None else 0.6 * ms
        target.errorbar(x[ok], y[ok], yerr=np.vstack([ey_lo[ok], ey[ok]]) if ey is not None else None,
                        xerr=ex[ok] if ex is not None else None, fmt="none", ecolor=color, elinewidth=w,
                        capthick=w, capsize=cap, zorder=z)
    if ey is None:
        return None
    return np.concatenate([y[ok] - ey_lo[ok], y[ok] + ey[ok]])


def _logs(spec: FigureSpec, right: bool) -> tuple[bool, bool]:
    yax = spec.y2 if (right and spec.y2 is not None) else spec.y
    return spec.x.scale == "log", yax.scale == "log"


def _catmull_rom(px: np.ndarray, py: np.ndarray, n: int = 12) -> tuple[np.ndarray, np.ndarray]:
    """Centripetal Catmull-Rom through the points (no overshoot loops): Origin's smooth 'Spline' look."""
    keep = np.r_[True, (np.diff(px) != 0) | (np.diff(py) != 0)]
    px, py = px[keep], py[keep]
    if px.size < 3:
        return px, py
    P = np.column_stack([px, py])
    P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]])
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        t0 = 0.0
        t1 = t0 + max(np.hypot(*(p1 - p0)) ** 0.5, 1e-12)
        t2 = t1 + max(np.hypot(*(p2 - p1)) ** 0.5, 1e-12)
        t3 = t2 + max(np.hypot(*(p3 - p2)) ** 0.5, 1e-12)
        t = np.linspace(t1, t2, n, endpoint=False)[:, None]
        a1 = (t1 - t) / (t1 - t0) * p0 + (t - t0) / (t1 - t0) * p1
        a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2
        a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3
        b1 = (t2 - t) / (t2 - t0) * a1 + (t - t0) / (t2 - t0) * a2
        b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3
        out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    out.append(P[-2][None, :])
    c = np.vstack(out)
    return c[:, 0], c[:, 1]


def _draw_connected(target, s: Series, x, y, lw: float, z: float, logs: tuple[bool, bool]) -> None:
    """O-009: the line of a curve as a smooth spline (on log axes in log space) or as steps (Origin 'Step Horz')."""
    kw = dict(ls=mpl_linestyle(s.line_style), lw=lw, color=s.color, zorder=z, solid_capstyle="butt",
              dash_capstyle="butt")
    if s.connect == "step":
        target.plot(x, y, drawstyle="steps-post", **kw)
        return
    xlog, ylog = logs
    ok = np.isfinite(x) & np.isfinite(y) & ((x > 0) | (not xlog)) & ((y > 0) | (not ylog))
    runs = np.split(np.arange(x.size), np.where(~ok)[0])
    for idx in runs:
        idx = idx[ok[idx]]
        if idx.size < 2:
            continue
        tx = np.log10(x[idx]) if xlog else x[idx]
        ty = np.log10(y[idx]) if ylog else y[idx]
        cx, cy = _catmull_rom(tx, ty)
        target.plot(10 ** cx if xlog else cx, 10 ** cy if ylog else cy, **kw)


def _box_groups(s: Series, x, y, cats: list[str]) -> list[tuple[float, np.ndarray]]:
    """(position, values) per box: one per X value, or one for the whole column at its category slot."""
    if s.box_group == "series":
        v = y[np.isfinite(y)]
        return [(float(cats.index(s.label or s.y)), v)] if v.size else []
    ok = np.isfinite(x) & np.isfinite(y)
    return [(float(u), y[ok & (x == u)]) for u in np.unique(x[ok])]


def _draw_boxes(ax, s: Series, si: int, pos_vals, k: float, ms: float, lw: float):
    """Origin's default box chart: box 25-75 %, whiskers 1.5 IQR, median line, mean as a small square,
    outliers as open symbols; optional data points beside each box (Origin 'Box + data')."""
    from matplotlib import cbook
    slot = np.array([p for p, _ in pos_vals])
    spacing = float(np.min(np.diff(np.unique(slot)))) if np.unique(slot).size > 1 else 1.0
    w = s.bar_width * spacing * (0.55 if s.box_points else 1.0)
    pos = slot - (0.5 * w + 0.02 * spacing if s.box_points else 0.0)   # box + points share the slot
    stats = [cbook.boxplot_stats(v, whis=1.5)[0] for _, v in pos_vals]
    style = _bar_kw(s, k)
    edge = s.color
    lwb = style["linewidth"]
    z = s.z if s.z is not None else 2.5
    ax.bxp(stats, positions=pos, widths=w, patch_artist=True, showmeans=True, manage_ticks=False, zorder=z,
           boxprops=dict(facecolor=style["facecolor"], edgecolor=edge, linewidth=lwb),
           medianprops=dict(color=edge, linewidth=lwb), whiskerprops=dict(color=edge, linewidth=lwb),
           capprops=dict(color=edge, linewidth=lwb),
           meanprops=dict(marker="s", markerfacecolor="white", markeredgecolor=edge, markersize=ms * 0.55,
                          markeredgewidth=lwb),
           flierprops=dict(marker="o", markerfacecolor="none", markeredgecolor=s.color, markersize=ms * 0.55,
                           markeredgewidth=lwb * 0.8))
    for b in ax.patches[-len(stats):]:
        b.set_gid("ncdl-bar")                     # legend placement treats boxes as data
    xb, yb = [pos - w / 2, pos + w / 2], [np.concatenate([v for _, v in pos_vals])]
    if s.box_points:                              # values beside the box, spread so they do not pile up
        rng = np.random.default_rng(1000 + si)
        for p, v in pos_vals:
            xj = p + 0.5 * w * 0.9 + 0.04 * spacing + rng.uniform(-0.5, 0.5, v.size) * 0.7 * w
            ax.plot(xj, v, ls="None", zorder=z + 0.5, **_marker_kw(s.color, s.marker if s.marker != "none" else "o",
                                                                    ms * 0.6, lw * 0.4, s.marker_fill))
            xb.append(xj)
    return np.concatenate(xb), np.concatenate(yb)


def _lighter(color: str, f: float = 0.55) -> str:
    """A tint of the colour (mixed with white): box faces under a median line of the full colour."""
    import matplotlib.colors as mc
    r, g, b = mc.to_rgb(color)
    return mc.to_hex((r + (1 - r) * f, g + (1 - g) * f, b + (1 - b) * f))


def _darker(color: str, f: float = 0.65) -> str:
    """The same hue, darker: a curve drawn over bars of that colour (Origin draws the normal curve darker)."""
    import matplotlib.colors as mc
    r, g, b = mc.to_rgb(color)
    return mc.to_hex((r * f, g * f, b * f)) if (r, g, b) != (0, 0, 0) else "#000000"


def _draw_fit(target, s: Series, si: int, x, y, lw: float, res: RenderResult) -> None:
    """B-014: least-squares fit of one series, drawn as a dashed line in the series colour."""
    try:
        r = F.fit(x, y, s.fit, s.fit_range)
    except (ValueError, np.linalg.LinAlgError) as e:
        res.warnings.append(f"fit of '{s.label or s.y}': {e}")
        return
    target.plot(r.xfit, r.yfit, ls=(0, theme.DASHES["dash"]), lw=lw, color=s.color,
                zorder=(s.z if s.z is not None else 3) + 0.6, solid_capstyle="butt", dash_capstyle="butt")
    res.fits.append(dict(series=si, label=s.label or s.y, color=s.color, model=r.model, params=r.params,
                         r2=r.r2, n=r.n, equation=r.equation, text=s.fit_text))
