"""Axis words from column names: `VGS` -> V_{GS}, `GateV` -> V_{G}, `Imeas_VGS-1.5` -> 'V_{GS} = -1.5 V'."""
from __future__ import annotations

import re

from ..formats.vocabulary import QUANTITIES

KEITHLEY_SYMBOL = {"gatev": "V_{G}", "drainv": "V_{D}", "sourcev": "V_{S}", "draini": "I_{D}",
                   "gatei": "I_{G}", "sourcei": "I_{S}"}
PARAM_RE = re.compile(r"(?P<name>[VIT][A-Za-z]{0,6})[=_ ]?(?P<val>[+-]?\d+(?:\.\d+)?)(?P<unit>[A-Za-zµ]{0,3})$")


def first_token(label: str) -> str:
    tok = re.split(r"[^A-Za-z#]+", label.strip())
    return next((t for t in tok if t), label.strip())


_first_token = first_token


def axis_symbol(c) -> str:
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


def norm_label(v) -> str:
    t = str(v).strip()
    try:
        f = float(t)
        return str(int(f)) if f.is_integer() else t
    except ValueError:
        return t
