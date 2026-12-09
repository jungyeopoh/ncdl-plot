"""How to plot a data set: the graph side's half of the old detect module (the automatic recipe).

Input: format 1 (formats/dataset.py), whatever importer produced it. Output: a FigureSpec for the renderer.
Roles (x / y / group / right axis), log scales, colours, symbols and labels are decided here; what each
column IS was decided by the importer and io/columns.py.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

from ..common.labels import axis_symbol, first_token as _first_token, norm_label as _norm_label, param_label
from ..common.tables import features, row_mask
from ..common.units import best_prefix, split_header, unit_base
from ..formats.dataset import ColumnInfo, DataSet
from ..formats.vocabulary import QUANTITIES, X_PREFERENCE, Y_PREFERENCE
from . import theme
from .recipe import leakage_look
from .spec import Axis, Condition, DataSource, FigureSpec, Heatmap, Legend, Series, Size


READ_NUMBER = "Read number"   # F-032: X of tables with no X column (RTN reads): the row formula, 1..N
_NO_TRACE = ("count", "time", "category", "unknown")


def read_number_ys(cols: list[ColumnInfo], kind: str = "columns") -> list[str]:
    """F-032 (PI): columns that are all readings of one quantity (RTN: "1st..4th Layer (nA)"), with no
    column that could be X, are plotted against the read number. Returns those columns, else []."""
    if kind == "matrix":
        return []
    free = [c for c in cols if not any(c.features.get(k) for k in ("constant", "flag", "skip", "error"))]
    if not free or any(c.features.get("categorical") for c in free):
        return []
    if len({(c.quantity, c.unit) for c in free}) != 1 or free[0].quantity in _NO_TRACE:
        return []
    if any(c.features.get(k) for c in free for k in ("x_hint", "sweep", "monotonic", "repeating")):
        return []
    return [c.name for c in free]


def assign_roles(cols: list[ColumnInfo], x: str | None = None, y: list[str] | None = None,
                 group: str | None = None, y2: list[str] | None = None) -> list[ColumnInfo]:
    auto_y = y is None
    for c in cols:
        c.role = "unused"
        if c.features.get("constant"):
            c.role = "constant"
        elif c.features.get("flag"):
            c.role = "flag"
    free = [c for c in cols if c.role == "unused" and not c.features.get("skip") and not c.features.get("error")]
    trace = read_number_ys(cols) if x is None and y is None and group is None and y2 is None else []
    if trace:                    # F-032: every column is Y; X is the read number (no column has role X)
        for c in cols:
            if c.name in trace:
                c.role = "y"
        return cols
    if x is None:
        def xkey(c):
            pref = X_PREFERENCE.index(c.quantity) if c.quantity in X_PREFERENCE else len(X_PREFERENCE)
            shape = c.features.get("sweep") or c.features.get("monotonic") or c.features.get("repeating")
            step_var = c.features.get("blocks", False)  # a few repeated values = series parameter, not X
            hint = 0 if (c.features.get("x_hint") or (c.features.get("categorical") and
                                                      not c.features.get("repeats"))) else 1   # adapter: swept terminal
            return (hint, 1 if c.features.get("group_hint") else 0, 0 if shape else 1, 1 if step_var else 0,
                    pref, cols.index(c))
        cand = sorted([c for c in free if not c.features.get("repeats")] or free, key=xkey)
        x = cand[0].name if cand else cols[0].name
    for c in cols:
        if c.name == x:
            c.role = "x"
    # B-038: side-by-side data sets ("Vg, Id, Vg, Id" for two devices): later copies of the X column are
    # the X of the Y columns to their right, never Y or right-axis data themselves
    xc0 = next((c for c in cols if c.role == "x"), None)
    if xc0 is not None:
        base = split_header(str(xc0.name).strip())[0].lower()
        for c in cols:
            if c is not xc0 and c.role == "unused" and c.quantity == xc0.quantity and \
                    re.sub(r"\.\d+$", "", split_header(str(c.name).strip())[0].lower().strip()) == base:
                c.features["x_pair"] = True
                c.role = "xpair"
    if group is None and y is None:
        g = [c for c in cols if c.role == "unused" and c.features.get("blocks") and not c.features.get("skip")]
        g.sort(key=lambda c: 0 if c.features.get("group_hint") else 1)
        group = g[0].name if g else None
    for c in cols:
        if c.name == group:
            c.role = "group"
    if y is None:
        rest = [c for c in cols if c.role == "unused" and not c.features.get("skip")
                and not c.features.get("categorical") and not c.features.get("error")]
        hinted = [c for c in rest if c.features.get("y_hint")]
        rest = hinted or rest            # adapter: what the test measures (not formulas, not forced values)
        if rest:
            primary = min(rest, key=lambda c: (Y_PREFERENCE.index(c.quantity) if c.quantity in Y_PREFERENCE
                                               else 99, cols.index(c)))
            y = [c.name for c in rest if c.quantity == primary.quantity]
        else:
            y = []
    for c in cols:
        if c.name in y:
            c.role = "y"
    if y2 is None and auto_y and y:
        # B-005: one other measured quantity (e.g. applied pulse voltage next to current) -> right axis
        primary_q = next(c.quantity for c in cols if c.name == y[0])
        rest = [c for c in cols if c.role == "unused" and c.quantity not in ("unknown", "count", "category", primary_q)
                and not c.features.get("skip") and not c.features.get("error")]
        if any(c.features.get("y_hint") for c in cols):
            rest = [c for c in rest if c.features.get("y_hint")]
        y2 = [c.name for c in rest] if rest and len({c.quantity for c in rest}) == 1 else []
    for c in cols:
        if c.name in (y2 or []):
            c.role = "y2"
    return cols


def _scale_for(c: ColumnInfo, values: np.ndarray, log: bool) -> tuple[float, str]:
    """Factor from file values to plotted values and the unit shown on the axis."""
    if not c.unit:
        return 1.0, ""
    f0, base = unit_base(c.unit)
    if log or base not in ("A", "V", "s", "F", "S", "W", "Hz"):
        return 1.0, c.unit
    raw_max = float(np.nanmax(np.abs(values))) if values.size else 0.0
    if f0 != 1.0 and 0.01 <= raw_max < 10000:
        return 1.0, c.unit          # the header already chose a prefix (ms, µA, kΩ): keep the file's unit
    unit, f1 = best_prefix(raw_max * f0, base)
    return f0 * f1, unit


def _colors(n: int, ordered: bool) -> tuple[list[str], list[str]]:
    if n == 1:
        return ["#000000"], ["o"]
    if ordered and n >= 3:
        g = theme.LAB_GRADIENT
        idx = np.linspace(0, len(g) - 1, n).round().astype(int)
        return [g[i] for i in idx], ["o"] * n
    return [theme.ORIGIN_COLORS[i % 10] for i in range(n)], [theme.MARKER_CYCLE[i % 10] for i in range(n)]


# ---------------------------------------------------------------- spec
def auto_spec(ds: DataSet, x: str | None = None, y: list[str] | None = None,
              group: str | None = None, xlog: bool | None = None, ylog: bool | None = None,
              quantities: dict[str, str] | None = None, size: Size | None = None,
              y2: list[str] | None = None, y2log: bool | None = None,
              formulas: dict[str, str] | None = None) -> FigureSpec:
    """Format 1 (a data set, formula columns already added) -> a ready-to-plot figure spec.
    x / y / group / y2 / quantities are the user's corrections from the column panel; `formulas` is only
    recorded in the spec so the figure re-computes them from the raw file."""
    path, sheet, df = Path(ds.source or "data"), ds.sheet, ds.table
    if x is None and y is None and not formulas and ds.kind == "matrix":
        return matrix_spec(ds, size)
    cols = ds.copy_columns()
    for c in cols:  # user corrections from the column panel
        if quantities and c.name in quantities:
            c.quantity, c.confidence = quantities[c.name], 1.0
        if not c.unit and c.quantity in ("voltage", "current"):
            c.unit = QUANTITIES[c.quantity][1]  # instrument names (GateV, Id) are in SI base units
    if x is None and y is None and group is None and y2 is None and read_number_ys(cols, ds.kind):
        x, y = READ_NUMBER, read_number_ys(cols)       # F-032: readings in file order -> vs read number
        formulas = {**(formulas or {}), READ_NUMBER: "row"}
    if x == READ_NUMBER and x not in df.columns and (formulas or {}).get(x) == "row":
        df = df.assign(**{x: np.arange(1, len(df) + 1, dtype=float)})    # the row formula, as io/formulas
    if x == READ_NUMBER and not any(c.name == x for c in cols):
        cols.append(ColumnInfo(x, x, "", "count", 1.0, features={"integer": True, "monotonic": True}))
    assign_roles(cols, x=x, y=y, group=group, y2=y2)
    xc = next(c for c in cols if c.role == "x")
    ycs = [c for c in cols if c.role == "y"]
    gc = next((c for c in cols if c.role == "group"), None)
    if not ycs:
        raise ValueError(f"No Y column found in {path.name}: {[c.name for c in cols]}")
    notes = []
    y2cs = [c for c in cols if c.role == "y2"]
    mixed = [c for c in ycs if c.quantity != ycs[0].quantity]
    if mixed:  # one axis shows one kind of quantity
        ycs = [c for c in ycs if c.quantity == ycs[0].quantity]
        if not y2cs:
            y2cs = mixed                      # a different quantity marked Y goes to the right axis
    if y2cs:
        drop = [c for c in y2cs if c.quantity != y2cs[0].quantity]
        y2cs = [c for c in y2cs if c.quantity == y2cs[0].quantity]
        if drop:
            notes.append("not plotted (a third quantity): " + ", ".join(f"{c.name} [{c.quantity}]" for c in drop))

    if xc.features.get("categorical"):
        return _category_spec(ds, xc, ycs + y2cs, size, formulas, notes)
    names = list(df.columns)
    xs_all = [c.name for c in cols if c.role in ("x", "xpair")]

    def pair_x(yname: str) -> str:
        """the X column nearest to the left of this Y column (side-by-side data sets)"""
        left = [n for n in xs_all if names.index(n) < names.index(yname)]
        return max(left, key=names.index) if left and len(xs_all) > 1 else xc.name

    xv = np.concatenate([df[n].to_numpy(dtype=float) for n in xs_all]) if len(xs_all) > 1 else \
        df[xc.name].to_numpy(dtype=float)
    yv = np.concatenate([df[c.name].to_numpy(dtype=float) for c in ycs])
    yq = ycs[0].quantity
    if ylog is None:
        dec = features(np.abs(yv)).get("decades", 0)
        ylog = (yq == "current" and dec >= 4) or (yq == "resistance" and dec >= 2)
    if xlog is None:
        xlog = xc.quantity in ("time", "frequency") and xc.features.get("positive") and \
            xc.features.get("decades", 0) >= 3
    xf, xunit = _scale_for(xc, xv, xlog)
    yf, yunit = _scale_for(ycs[0], yv, ylog)

    groups = [None]
    if gc is not None and gc.features.get("categorical"):    # names: in the order they appear
        groups = list(dict.fromkeys(df[gc.name].dropna().astype(str).str.strip()))
    elif gc is not None:
        groups = sorted(np.unique(df[gc.name].dropna().to_numpy(dtype=float)))
    n_series = len(groups) * len(ycs)
    # F-017: secondary columns (FET gate leakage) share their group's colour as a dashed line, no symbols
    prim = [c for c in ycs if not c.features.get("secondary")] or ycs
    ycs = prim + [c for c in ycs if c not in prim]
    ordered = gc is not None or (len(prim) >= 3 and all(param_label(c.label) for c in prim))
    colors, markers = _colors(len(groups) * len(prim), ordered)
    n_pts = len(df) / max(len(groups), 1)
    # F-009 (PI): measured sweeps as line + symbols, symbols thinned to about 20 per curve.
    # Pulse/cycle data keep symbols only; spectra and long time traces stay lines.
    base_k = (size or Size()).base_pt / 15
    every = 1
    read_x = xc.name == READ_NUMBER and (formulas or {}).get(READ_NUMBER) == "row"
    if read_x:                   # F-032: a trace of readings, as a time trace (not the count -> scatter rule)
        kind = "line" if n_pts > 40 else "line+symbol"
    elif xc.quantity == "count" and n_pts <= 400:
        kind = "scatter"
    elif xc.quantity in ("wavenumber", "energy", "wavelength") or (xc.quantity == "time" and n_pts > 40):
        kind = "line"
    else:
        kind = "line+symbol"     # F-018 (PI): a symbol on every measured point, as in Origin
    msize = None if n_pts <= 40 else theme.AT15["marker_size"] * 0.75 * base_k
    series, i = [], 0
    for gv in groups:
        gi = i                                  # first primary series of this group
        for c in ycs:
            secondary = c.features.get("secondary") and c not in prim
            if gc is not None:
                if isinstance(gv, str):                # device / sample names
                    glab = gv
                else:
                    glab = f"{axis_symbol(gc)} = {gv:g} {gc.unit}".strip()
                    if gc.features.get("group_hint"):      # Keithley runs: "Run 2", "Cycle 3"
                        glab = f"{axis_symbol(gc)} {gv:g}"
                label = glab if len(ycs) == 1 else f"{axis_symbol(c)}, {glab}"
                where = [Condition(col=gc.name, op="==", value=gv if isinstance(gv, str) else float(gv), tol=1e-9)]
            else:
                label = param_label(c.label) or axis_symbol(c)
                where = []
            if secondary:
                series.append(leakage_look(Series(data="d", x=pair_x(c.name), y=c.name,
                                                  label=label if n_series > 1 else None, where=where,
                                                  x_factor=xf, y_factor=yf, abs_y=bool(ylog), arrows="none"),
                                           colors[gi]))
                continue
            series.append(Series(data="d", x=pair_x(c.name), y=c.name, label=label if n_series > 1 else None,
                                 kind=kind, color=colors[i], marker=markers[i], where=where, marker_size=msize,
                                 every=every,
                                 x_factor=xf, y_factor=yf, abs_y=bool(ylog),
                                 arrows="none"))  # F-006: PI adds arrows in PowerPoint; option stays
            i += 1

    labs = [s.label for s in series]
    if len(series) > 1 and len(set(labs)) < len(labs):     # same names (two devices): number them
        seen: dict = {}
        upd = []
        for s in series:
            seen[s.label] = seen.get(s.label, 0) + 1
            upd.append(s)
        count: dict = {}
        series = []
        for s in upd:
            if seen[s.label] > 1:
                count[s.label] = count.get(s.label, 0) + 1
                s = s.model_copy(update={"label": f"{s.label or ''} #{count[s.label]}".strip()})
            series.append(s)
    if kind == "line" and yq == "intensity" and len(series) >= 2 and not ylog:
        series = stack_offsets(series, df)        # B-013: spectra are stacked, y numbers hidden (a.u.)

    y2a = None
    legend_needed = True
    if y2cs:
        y2v = np.concatenate([df[c.name].to_numpy(dtype=float) for c in y2cs])
        q2 = y2cs[0].quantity
        if y2log is None:
            dec2 = features(np.abs(y2v)).get("decades", 0)
            y2log = (q2 == "current" and dec2 >= 4) or (q2 == "resistance" and dec2 >= 2)
        f2, unit2 = _scale_for(y2cs[0], y2v, y2log)
        start = len(series)
        n2 = len(groups) * len(y2cs)
        used = {s.color.upper() for s in series} | ({c.upper() for c in theme.LAB_GRADIENT} if ordered else set())
        # next to a green->red run gradient, reds and magenta read as one more run: use blue first
        pool = ["#0000FF", "#008080", "#8000FF", "#000080"] if ordered else theme.ORIGIN_COLORS[1:]
        free = [c for c in pool if c.upper() not in used] or pool
        for j, c in enumerate(y2cs):
            # right-axis colour differs from every left series (Run 2 red vs a red V axis was ambiguous)
            col = theme.ORIGIN_COLORS[(start + j) % 10] if not ordered and gc is None else free[j % len(free)]
            for gv in groups:   # one right series per group: no line jumping from one run to the next
                where = [Condition(col=gc.name, op="==", value=gv if isinstance(gv, str) else float(gv), tol=1e-9)] if gc is not None else []
                series.append(Series(data="d", x=xc.name, y=c.name, label=axis_symbol(c), kind=kind, color=col,
                                     marker=theme.MARKER_CYCLE[(start + j) % 10], x_factor=xf, y_factor=f2, every=every,
                                     abs_y=bool(y2log), axis="right", marker_size=msize, where=where))
        if n_series == 1 and n2:
            series[0] = series[0].model_copy(update={"label": axis_symbol(ycs[0])})
        legend_needed = not (n_series == 1 and n2 == 1)  # one line per side: coloured axes say which is which
        y2a = Axis(title=f"{', '.join(axis_symbol(c) for c in y2cs[:3])} ({unit2})" if unit2 else
                   ", ".join(axis_symbol(c) for c in y2cs[:3]), scale="log" if y2log else "linear")

    def title(c, unit, multi=False):
        sym = axis_symbol(c)
        if multi:
            toks = sorted({_first_token(k.label) for k in ycs}, key=[_first_token(k.label) for k in ycs].index)
            if len(toks) == 1:
                sym = axis_symbol(ColumnInfo(c.name, toks[0], c.unit, c.quantity, 1))
            elif len(toks) <= 3 and c.quantity != "intensity":   # sample names are not symbols (spectra)
                sym = ", ".join(axis_symbol(k) for k in ycs)
            else:
                sym = QUANTITIES.get(c.quantity, ("",))[0] or sym
        if c.quantity in ("intensity",) and unit in ("", "a.u."):
            return f"{sym} (a.u.)"
        return f"{sym} ({unit})" if unit else sym

    xa = Axis(title=READ_NUMBER if read_x else title(xc, xunit), scale="log" if xlog else "linear",
              reverse=xc.quantity == "energy")
    multi_y = len(ycs) > 1 and (gc is None or any(c.features.get("secondary") for c in ycs))
    ya = Axis(title=title(ycs[0], yunit, multi=multi_y), scale="log" if ylog else "linear",
              tick_labels=not (yq == "intensity" and ycs[0].unit in ("", "a.u.")))
    spec = FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=sheet, sha256=ds.sha256,
                                                          formulas=dict(formulas or {}))},
                      series=series, x=xa, y=ya, y2=y2a, legends=[Legend()] if legend_needed else [],
                      size=size or Size(), notes=notes)
    return attach_errors(spec, cols)


def attach_errors(spec: FigureSpec, cols: list[ColumnInfo]) -> FigureSpec:
    """B-035: an error column right after a Y column (or named '<Y> std') gives that series ± bars."""
    names = [c.name for c in cols]
    err = {c.name for c in cols if c.features.get("error")}
    out = []
    for s in spec.series:
        e = None
        i = names.index(s.y) if s.y in names else -1
        if 0 <= i < len(names) - 1 and names[i + 1] in err:
            e = names[i + 1]
        else:
            lab = split_header(s.y)[0].lower()
            e = next((n for n in err if split_header(n)[0].lower().startswith(lab + " ")), None)
        out.append(s.model_copy(update={"yerr": e}) if e and s.yerr is None else s)
    spec.series = out
    return spec


def stack_offsets(series: list[Series], df: pd.DataFrame, gap: float = 0.1) -> list[Series]:
    """B-013: first curve at the bottom; each next one lifted by the largest curve height (+10 %)."""
    vals = []
    for s in series:
        v = df[s.y].to_numpy(dtype=float)[row_mask(df, s.where)] * s.y_factor
        v = np.abs(v) if s.abs_y else v
        vals.append(v[np.isfinite(v)])
    heights = [float(v.max() - v.min()) if v.size else 0.0 for v in vals]
    step = max(heights or [0.0]) * (1 + gap)
    out, base = [], 0.0
    for s, v in zip(series, vals):
        lo = float(v.min()) if v.size else 0.0
        out.append(s.model_copy(update={"y_offset": base - lo}))
        base += step
    return out


def _heatmap_spec(ds: DataSet, size: Size | None) -> FigureSpec:
    path, sheet, df = Path(ds.source or "data"), ds.sheet, ds.table
    head = str(df.columns[0]).strip()
    parts = re.split(r"\s*[\\/]\s*", head, maxsplit=1)
    ytitle, xtitle = (parts[0], parts[1]) if len(parts) == 2 else (head, "")
    if ytitle.lower().startswith("col"):
        ytitle = ""
    df = df.rename(columns={c: _norm_label(c) for c in df.columns[1:]})
    hm = Heatmap(data="d", columns=[str(c) for c in df.columns[1:]], row_labels=str(df.columns[0]))
    return FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=sheet, sha256=ds.sha256)},
                      series=[], x=Axis(title=xtitle), y=Axis(title=ytitle), heatmap=hm, legends=[],
                      size=size or Size())


def matrix_spec(ds: DataSet, size: Size | None = None) -> FigureSpec:
    """O-004: any table as a colour map (PUF bit maps, arrays): every numeric column is a matrix column;
    a first text column names the rows, otherwise rows are numbered from 1."""
    path, df = Path(ds.source or "data"), ds.table
    first = df.columns[0]
    rest = list(df.columns[1:])
    if len(df) == len(rest) and [_norm_label(v) for v in df[first]] == [_norm_label(c) for c in rest]:
        return _heatmap_spec(ds, size)            # confusion matrix: names on both axes
    rows = str(first) if not pd.api.types.is_numeric_dtype(df[first]) else None
    cols = [str(c) for c in df.columns if str(c) != rows and pd.api.types.is_numeric_dtype(df[c])]
    vals = df[cols].to_numpy(dtype=float)
    bits = bool(np.isin(vals[np.isfinite(vals)], (0.0, 1.0)).all())
    small = len(cols) <= 16 and len(df) <= 16      # numbers only fit in large cells
    hm = Heatmap(data="d", columns=cols, row_labels=rows, values=small and not bits,
                 cmap="Greys" if bits else "Blues", colorbar=not bits)   # 0/1 maps: black / white, no bar
    return FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=ds.sheet, sha256=ds.sha256)},
                      series=[], x=Axis(title=""), y=Axis(title=""), heatmap=hm, legends=[], size=size or Size())


def _category_spec(ds: DataSet, xc: ColumnInfo, ycs: list[ColumnInfo],
                   size: Size | None, formulas, notes: list[str]) -> FigureSpec:
    """B-012: names on X (samples, methods, states) -> grouped bars, one colour per Y column."""
    path, sheet, df = Path(ds.source or "data"), ds.sheet, ds.table
    ycs = [c for c in ycs if c.quantity == ycs[0].quantity] or ycs[:1]
    yv = np.concatenate([df[c.name].to_numpy(dtype=float) for c in ycs])
    yf, yunit = _scale_for(ycs[0], yv, False)
    n = len(ycs)
    colors = ["#000000"] if n == 1 else [theme.ORIGIN_COLORS[i % 10] for i in range(n)]
    series = [Series(data="d", x=xc.name, y=c.name, label=(param_label(c.label) or c.label) if n > 1 else None,
                     kind="bar", color=colors[i], marker_fill="filled" if n > 1 else "white",
                     y_factor=yf, bar_width=0.6 if n == 1 else 0.8)
              for i, c in enumerate(ycs)]
    sym = axis_symbol(ycs[0]) if n == 1 else (QUANTITIES.get(ycs[0].quantity, ("",))[0] or ycs[0].label)
    unit = yunit or ycs[0].unit
    ya = Axis(title=f"{sym} ({unit})" if unit else sym)
    xa = Axis(title=xc.label if xc.label.lower() not in ("name", "sample", "col1") else "")
    spec = FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=sheet, sha256=ds.sha256,
                                                          formulas=dict(formulas or {}))},
                      series=series, x=xa, y=ya, legends=[Legend()] if n > 1 else [], size=size or Size(),
                      notes=notes)
    return attach_errors(spec, ds.copy_columns())
