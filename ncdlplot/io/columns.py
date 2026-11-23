"""What each column is (voltage, current, time ...): the input side's half of the old detect module.

Evidence per column, added up: unit in the header (+3), header name (+2), value shape (+1). Instrument
importers (df.attrs["column_meta"], e.g. Keithley) override the guess. The result is the `columns` part of
format 1 (formats/dataset.py); how to plot them is decided on the graph side (core/auto.py).
"""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from ..common.labels import KEITHLEY_SYMBOL, axis_symbol, first_token as _first_token, norm_label as _norm_label
from ..common.tables import features, is_categorical
from ..common.units import split_header, unit_base
from ..formats.dataset import ColumnInfo
from ..formats.vocabulary import Y_PREFERENCE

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
ERROR_RE = re.compile(r"(?i)(?:^|[\s_\-(])(?:std|stdev|sd|sem|err|error|errors|deviation|σ)(?:$|[\s_\-)])|±")
GATE_I_RE = re.compile(r"^(?:gate\s*i|i[ _]?g|i[ _]?gs|gate\s*current|\|i[ _]?g\|)$", re.I)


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
            info.terminal = TERMINAL_WORDS.get(str(m.get("terminal") or "").strip().lower())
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
    for c in out:
        if c.terminal is None:
            c.terminal = terminal_of(c)
    return out


TERMINAL_WORDS = {"gate": "gate", "g": "gate", "drain": "drain", "d": "drain", "source": "source", "s": "source",
                  "body": "body", "bulk": "body", "sub": "body", "substrate": "body", "b": "body",
                  "top": "top", "te": "top", "bottom": "bottom", "bot": "bottom", "be": "bottom"}
_SUB_TERMINAL = {"G": "gate", "GS": "gate", "GD": "gate", "D": "drain", "DS": "drain", "S": "source", "SD": "source",
                 "B": "body", "BS": "body", "TE": "top", "BE": "bottom"}


def terminal_of(c: ColumnInfo) -> str | None:
    """gate / drain / source / body for a voltage or current column, from its axis symbol (V_{GS} -> gate)."""
    if c.quantity not in ("voltage", "current"):
        return None
    m = re.match(r"^[VI]_\{([A-Za-z]+)\}$", axis_symbol(c))
    return _SUB_TERMINAL.get(m.group(1).upper()) if m else None


def is_matrix(df: pd.DataFrame) -> bool:
    """B-019: first column = row names, the other column names are the same names (confusion matrix);
    O-004: or a bare matrix without a header (bit maps, arrays) in which no column is an X."""
    if is_bare_matrix(df):
        return True
    if df.shape[1] < 4 or df.shape[0] != df.shape[1] - 1:
        return False
    rest = df.columns[1:]
    if not all(pd.api.types.is_numeric_dtype(df[c]) for c in rest):
        return False
    return [_norm_label(v) for v in df.iloc[:, 0]] == [_norm_label(c) for c in rest]


def is_bare_matrix(df: pd.DataFrame) -> bool:
    """No header (columns col1, col2 ...), at least 4 numeric columns and 3 rows, and no column that sweeps
    or rises steadily (that would be an X: a headerless curve table stays a curve table)."""
    names = [str(c) for c in df.columns]
    if len(names) < 4 or len(df) < 3 or not all(re.fullmatch(r"col\d+", n) for n in names):
        return False
    if not all(pd.api.types.is_numeric_dtype(df[c]) for c in df.columns):
        return False
    for c in df.columns:
        f = features(df[c].to_numpy(dtype=float))
        if f.get("monotonic") or f.get("sweep"):
            return False
    return True
