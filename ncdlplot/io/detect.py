"""Guess what each column is (voltage, current, time, ...) and build a ready-to-plot spec.

Evidence per column, added up: unit in the header (+3), header name (+2), value shape (+1).
The GUI shows the guess per column; the user fixes a wrong one with a dropdown and the spec
is rebuilt with `auto_spec(..., quantities={col: "current"}, x=..., y=[...])`.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from ..core import theme
from ..core.spec import Axis, Condition, DataSource, FigureSpec, Legend, Series, Size
from .formulas import apply_formulas
from .loaders import read_table, sha256
from ..common.units import best_prefix, split_header, unit_base

# quantity -> (axis symbol, SI base unit)
QUANTITIES = {
    "voltage": ("V", "V"), "current": ("I", "A"), "time": ("t", "s"), "frequency": ("f", "Hz"),
    "capacitance": ("C", "F"), "conductance": ("G", "S"), "resistance": ("R", "Ω"),
    "count": ("N", ""), "temperature": ("T", "K"), "wavenumber": ("Raman Shift", "cm^{-1}"),
    "energy": ("Binding Energy", "eV"), "wavelength": ("Wavelength", "nm"), "intensity": ("Intensity", "a.u."),
    "percent": ("Accuracy", "%"), "power": ("P", "W"), "charge": ("Q", "C"), "unknown": ("", ""),
}
UNIT_TO_Q = {"V": "voltage", "A": "current", "s": "time", "Hz": "frequency", "F": "capacitance",
             "S": "conductance", "Ω": "resistance", "K": "temperature", "cm^{-1}": "wavenumber",
             "eV": "energy", "nm": "wavelength", "a.u.": "intensity", "counts": "intensity", "cps": "intensity",
             "%": "percent", "W": "power", "°C": "temperature", "C": "charge"}
WORDS_KO = {"전압": "voltage", "전류": "current", "시간": "time", "저항": "resistance", "컨덕턴스": "conductance",
            "전도도": "conductance", "주파수": "frequency", "펄스": "count", "펄스수": "count", "사이클": "count",
            "횟수": "count", "정확도": "percent", "인식률": "percent", "세기": "intensity", "강도": "intensity",
            "온도": "temperature", "정전용량": "capacitance", "파수": "wavenumber", "파장": "wavelength"}
WORDS = {
    "time": "time", "t": "time", "sec": "time", "elapsed": "time", "tpw": "time", "duration": "time",
    "freq": "frequency", "frequency": "frequency", "f": "frequency",
    "cycle": "count", "cycles": "count", "pulse": "count", "pulses": "count", "n": "count", "no": "count",
    "number": "count", "index": "count", "count": "count", "epoch": "count", "epochs": "count",
    "iteration": "count", "step": "count", "#": "count",
    "temp": "temperature", "temperature": "temperature",
    "cap": "capacitance", "capacitance": "capacitance", "c": "capacitance",
    "conductance": "conductance", "g": "conductance", "weight": "conductance",
    "resistance": "resistance", "r": "resistance", "hrs": "resistance", "lrs": "resistance", "res": "resistance",
    "intensity": "intensity", "counts": "intensity", "cps": "intensity", "pl": "intensity",
    "wavenumber": "wavenumber", "raman": "wavenumber", "shift": "wavenumber",
    "energy": "energy", "be": "energy", "binding": "energy", "wavelength": "wavelength", "lambda": "wavelength",
    "accuracy": "percent", "acc": "percent", "ratio": "percent", "efficiency": "percent",
    "voltage": "voltage", "bias": "voltage", "potential": "voltage",
    "current": "current", "gatev": "voltage", "drainv": "voltage", "sourcev": "voltage",
    "draini": "current", "gatei": "current", "sourcei": "current",
    "power": "power", "charge": "charge",
}
KEITHLEY_SYMBOL = {"gatev": "V_{G}", "drainv": "V_{D}", "sourcev": "V_{S}", "draini": "I_{D}",
                   "gatei": "I_{G}", "sourcei": "I_{S}"}
ERROR_RE = re.compile(r"(?i)(?:^|[\s_\-(])(?:std|stdev|sd|sem|err|error|errors|deviation|σ)(?:$|[\s_\-)])|±")
X_PREFERENCE = ["time", "frequency", "count", "wavenumber", "energy", "wavelength", "temperature", "voltage"]
Y_PREFERENCE = ["current", "conductance", "resistance", "intensity", "capacitance", "frequency", "percent",
                "voltage", "charge", "power", "time", "unknown"]
PARAM_RE = re.compile(r"(?P<name>[VIT][A-Za-z]{0,6})[=_ ]?(?P<val>[+-]?\d+(?:\.\d+)?)(?P<unit>[A-Za-zµ]{0,3})$")


@dataclass
class ColumnInfo:
    name: str
    label: str
    unit: str
    quantity: str
    confidence: float
    role: str = "unused"          # x | y | group | constant | flag | unused
    features: dict = field(default_factory=dict)
    scores: dict = field(default_factory=dict)
    symbol: str | None = None     # axis symbol from an instrument adapter (Keithley AI -> I)


# ---------------------------------------------------------------- features
def features(v: np.ndarray) -> dict:
    v = v[np.isfinite(v)]
    f = {"n": int(v.size)}
    if v.size == 0:
        return f | {"constant": True}
    uniq = np.unique(v)
    d = np.diff(v)
    nz = d[d != 0]
    f["unique"] = int(uniq.size)
    f["constant"] = uniq.size == 1
    f["flag"] = uniq.size == 2 and set(np.round(uniq, 9)) <= {0.0, 1.0}
    f["integer"] = bool(np.all(np.abs(v - np.round(v)) < 1e-9))
    f["monotonic"] = bool(nz.size and (np.all(nz > 0) or np.all(nz < 0)))
    sign_changes = int(np.sum(np.diff(np.sign(nz)) != 0)) if nz.size > 1 else 0
    f["sweep"] = bool(nz.size >= 3 and sign_changes <= 6 and (np.median(np.abs(nz)) > 0) and
                      np.std(np.abs(nz)) < 0.5 * np.mean(np.abs(nz)))
    f["round_trip"] = bool(f["sweep"] and 1 <= sign_changes <= 6)
    # repeated sweeps (long format X): resets to the start value several times
    f["repeating"] = bool(nz.size > 6 and 1 <= sign_changes <= 40 and uniq.size < v.size * 0.8)
    a = np.abs(v[v != 0])
    f["decades"] = float(math.log10(a.max() / a.min())) if a.size else 0.0
    f["positive"] = bool(np.all(v > 0))
    f["mixed_sign"] = bool(np.any(v > 0) and np.any(v < 0))
    runs = np.sum(d != 0) + 1
    f["blocks"] = bool(2 <= uniq.size <= 12 and runs <= uniq.size * 2 and v.size >= 3 * uniq.size)
    return f


def _first_token(label: str) -> str:
    tok = re.split(r"[^A-Za-z#]+", label.strip())
    return next((t for t in tok if t), label.strip())


def guess(name: str, values: np.ndarray) -> ColumnInfo:
    label, unit = split_header(name)
    tok = _first_token(label)
    low = label.lower().strip()
    f = features(values)
    scores: dict[str, float] = {}
    _, base = unit_base(unit) if unit else (1.0, "")
    q_unit = UNIT_TO_Q.get(base) or UNIT_TO_Q.get(unit)
    if q_unit:
        scores[q_unit] = scores.get(q_unit, 0) + 3
    q_word = WORDS.get(low) or WORDS.get(tok.lower()) or WORDS_KO.get(low.replace(" ", "")) or \
        next((q for w, q in sorted(WORDS_KO.items(), key=lambda t: -len(t[0])) if w in low), None)  # 게이트 전압
    if not q_word and " " in low:
        q_word = next((WORDS[w] for w in low.split() if w in WORDS), None)
    if not q_word and re.match(r"^V[A-Za-z]{0,5}$", tok):
        q_word = "voltage"
    if not q_word and re.match(r"^I[A-Za-z]{0,6}$", tok) and tok.lower() not in ("index", "intensity", "iteration"):
        q_word = "current"
    if not q_word and re.match(r"^(t|time)[a-z]{0,4}$", tok):
        q_word = "time"
    if q_word:
        scores[q_word] = scores.get(q_word, 0) + 2
        # B-021: terminal names written by instruments (GateV, DrainI, Vg, Id, VDS ...) leave no doubt
        if tok.lower() in KEITHLEY_SYMBOL or re.match(r"^[VI](?:[dgsb]|[DGSB]{1,2}|ds|gs|bs)$", tok):
            scores[q_word] += 2.5
    # value shape
    if f.get("decades", 0) >= 3 and not f.get("monotonic"):
        scores["current"] = scores.get("current", 0) + 1
    if f.get("integer") and f.get("monotonic") and values.size > 3:
        scores["count"] = scores.get("count", 0) + 0.5
    if not scores:
        return ColumnInfo(name, label, unit, "unknown", 0.0, features=f)
    q = max(scores, key=lambda k: (scores[k], -Y_PREFERENCE.index(k) if k in Y_PREFERENCE else 0))
    return ColumnInfo(name, label, unit, q, min(scores[q] / 5.0, 1.0), features=f, scores=scores)


def analyze(df: pd.DataFrame) -> list[ColumnInfo]:
    """Guess every column; instrument adapters (df.attrs["column_meta"]) override the guess."""
    meta = df.attrs.get("column_meta", {}) or {}
    dx, dy = df.attrs.get("default_x"), set(df.attrs.get("default_y", []) or [])
    out = []
    from ..common.tables import is_categorical
    for c in df.columns:
        if is_categorical(df, c):   # B-012: sample / method / state names -> category axis
            label, unit = split_header(c)
            n = int(df[c].notna().sum())
            u = int(df[c].nunique())
            rep = u < n                          # names repeat (long format: Device A rows, Device B rows)
            out.append(ColumnInfo(c, label, unit, "category", 0.9,
                                  features={"n": n, "unique": u, "categorical": True, "repeats": rep,
                                            "blocks": rep and u <= 12}))
            continue
        info = guess(c, df[c].to_numpy(dtype=float))
        if ERROR_RE.search(info.label):          # B-035: "Std (%)", "Accuracy SD", "error", "±"
            info.features["error"] = True
        m = meta.get(c)
        if m:
            info.quantity, info.unit, info.symbol = m["quantity"], m.get("unit", ""), m.get("symbol")
            info.confidence = 0.95
            info.features.update(x_hint=c == dx, y_hint=c in dy, group_hint=bool(m.get("group")),
                                 skip=bool(m.get("skip")), secondary=bool(m.get("secondary")))
        out.append(info)
    # F-017: plain tables (CSV, hand-made xlsx) name the gate leakage too: GateI, Ig, I_G, "Gate current"
    if not meta:
        cur = [c for c in out if c.quantity == "current"]
        gate = [c for c in cur if GATE_I_RE.match(c.label.strip())]
        if gate and len(gate) < len(cur):
            for c in gate:
                c.features["secondary"] = True
    return out


GATE_I_RE = re.compile(r"^(?:gate\s*i|i[ _]?g|i[ _]?gs|gate\s*current|\|i[ _]?g\|)$", re.I)


# ---------------------------------------------------------------- roles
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


# ---------------------------------------------------------------- labels
def axis_symbol(c: ColumnInfo) -> str:
    """`VGS` -> V_{GS}; `Id` -> I_{D}; `GateV` -> V_{G}; `tpw` -> t_{pw}; `Time` -> Time."""
    if c.symbol:
        return c.symbol
    label = c.label.strip()
    if re.search(r"[\uac00-\ud7a3]", label) and c.quantity in QUANTITIES:
        sym = QUANTITIES[c.quantity][0]        # Korean header -> English axis word (Arial has no Hangul)
        term = next((t for w, t in (("게이트", "G"), ("드레인", "D"), ("소스", "S")) if w in label), None)
        return f"{sym}_{{{term}}}" if term and c.quantity in ("voltage", "current") else sym
    tok = _first_token(label)
    if tok.lower() in KEITHLEY_SYMBOL:
        return KEITHLEY_SYMBOL[tok.lower()]
    m = re.match(r"^([VIRCGP])([A-Za-z]{1,5})$", tok)
    if m and c.quantity in ("voltage", "current", "resistance", "capacitance", "conductance", "power"):
        sub = m.group(2)
        sub = sub.upper() if (len(sub) <= 3 or sub.lower() == "reset") else sub.lower()   # V_{SET}, V_{RESET}
        return f"{m.group(1)}_{{{sub}}}"
    m = re.match(r"^(t|f)([a-z]{1,4})$", tok)
    if m and c.quantity in ("time", "frequency"):
        return f"{m.group(1)}_{{{m.group(2)}}}"
    if len(label) <= 2:
        return label
    words = label.replace("_", " ").split()
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in words)


def param_label(label: str) -> str | None:
    """`Imeas_VGS-1.5` -> 'V_{GS} = -1.5 V'; `dVeff_I10uA` -> 'I = 10 µA'."""
    parts = re.split(r"[_ ]", label)
    for p in parts[1:][::-1]:
        m = PARAM_RE.search(p)
        if m:
            name, val, unit = m.group("name"), m.group("val"), m.group("unit")
            sym = name[0] + (f"_{{{name[1:].upper()}}}" if len(name) > 1 else "")
            unit = unit.replace("u", "µ", 1) if unit.startswith("u") else unit
            unit = unit or {"V": "V", "I": "A", "T": "K"}.get(name[0], "")
            return f"{sym} = {val} {unit}".strip()
    return None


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
def auto_spec(path: str | Path, sheet=None, x: str | None = None, y: list[str] | None = None,
              group: str | None = None, xlog: bool | None = None, ylog: bool | None = None,
              quantities: dict[str, str] | None = None, size: Size | None = None,
              y2: list[str] | None = None, y2log: bool | None = None,
              formulas: dict[str, str] | None = None) -> FigureSpec:
    path = Path(path)
    df = apply_formulas(read_table(path, sheet), formulas)
    if x is None and y is None and not formulas and is_matrix(df):
        return _heatmap_spec(path, sheet, df, size)
    cols = analyze(df)
    for c in cols:  # user corrections from the column panel
        if quantities and c.name in quantities:
            c.quantity, c.confidence = quantities[c.name], 1.0
        if not c.unit and c.quantity in ("voltage", "current"):
            c.unit = QUANTITIES[c.quantity][1]  # instrument names (GateV, Id) are in SI base units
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
        return _category_spec(path, sheet, df, xc, ycs + y2cs, size, formulas, notes)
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
    if xc.quantity == "count" and n_pts <= 400:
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
                series.append(Series(data="d", x=pair_x(c.name), y=c.name, label=label if n_series > 1 else None,
                                     kind="line", color=colors[gi], marker="none", line_style="dash", where=where,
                                     x_factor=xf, y_factor=yf, abs_y=bool(ylog), arrows="none"))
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

    xa = Axis(title=title(xc, xunit), scale="log" if xlog else "linear",
              reverse=xc.quantity == "energy")
    multi_y = len(ycs) > 1 and (gc is None or any(c.features.get("secondary") for c in ycs))
    ya = Axis(title=title(ycs[0], yunit, multi=multi_y), scale="log" if ylog else "linear",
              tick_labels=not (yq == "intensity" and ycs[0].unit in ("", "a.u.")))
    spec = FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=sheet, sha256=sha256(path),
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
    from ..common.tables import row_mask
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


def _norm_label(v) -> str:
    t = str(v).strip()
    try:
        f = float(t)
        return str(int(f)) if f.is_integer() else t
    except ValueError:
        return t


def is_matrix(df: pd.DataFrame) -> bool:
    """B-019: first column = row names, the other column names are the same names (confusion matrix)."""
    if df.shape[1] < 4 or df.shape[0] != df.shape[1] - 1:
        return False
    rest = df.columns[1:]
    if not all(pd.api.types.is_numeric_dtype(df[c]) for c in rest):
        return False
    return [_norm_label(v) for v in df.iloc[:, 0]] == [_norm_label(c) for c in rest]


def _heatmap_spec(path: Path, sheet, df: pd.DataFrame, size: Size | None) -> FigureSpec:
    from ..core.spec import Heatmap
    head = str(df.columns[0]).strip()
    parts = re.split(r"\s*[\\/]\s*", head, maxsplit=1)
    ytitle, xtitle = (parts[0], parts[1]) if len(parts) == 2 else (head, "")
    if ytitle.lower().startswith("col"):
        ytitle = ""
    df = df.rename(columns={c: _norm_label(c) for c in df.columns[1:]})
    hm = Heatmap(data="d", columns=[str(c) for c in df.columns[1:]], row_labels=str(df.columns[0]))
    return FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=sheet, sha256=sha256(path))},
                      series=[], x=Axis(title=xtitle), y=Axis(title=ytitle), heatmap=hm, legends=[],
                      size=size or Size())


def _category_spec(path: Path, sheet, df: pd.DataFrame, xc: ColumnInfo, ycs: list[ColumnInfo],
                   size: Size | None, formulas, notes: list[str]) -> FigureSpec:
    """B-012: names on X (samples, methods, states) -> grouped bars, one colour per Y column."""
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
    spec = FigureSpec(name=path.stem, data={"d": DataSource(path=str(path), sheet=sheet, sha256=sha256(path),
                                                          formulas=dict(formulas or {}))},
                      series=series, x=xa, y=ya, legends=[Legend()] if n > 1 else [], size=size or Size(),
                      notes=notes)
    return attach_errors(spec, analyze(df))


def describe(path, sheet=None) -> str:
    df = read_table(path, sheet)
    cols = assign_roles(analyze(df))
    lines = [f"{'column':28} {'quantity':12} {'unit':8} {'role':9} conf  shape"]
    for c in cols:
        shape = ",".join(k for k in ("sweep", "round_trip", "monotonic", "blocks", "constant", "flag")
                         if c.features.get(k))
        lines.append(f"{c.name[:28]:28} {c.quantity:12} {c.unit:8} {c.role:9} {c.confidence:4.2f}  {shape}"
                     f"  {c.features.get('decades', 0):.1f} dec")
    return "\n".join(lines)
