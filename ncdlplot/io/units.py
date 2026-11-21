"""Header parsing (name + unit) and SI prefix scaling."""
from __future__ import annotations

import math
import re

PREFIX = {"p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6, "m": 1e-3, "": 1.0,
          "k": 1e3, "M": 1e6, "G": 1e9}
BASE_UNITS = ["V", "A", "s", "Hz", "F", "S", "Ohm", "Ω", "W", "eV", "K", "m", "g"]
OTHER_UNITS = ["%", "cm-1", "cm^-1", "cm⁻¹", "a.u.", "au", "arb. units", "counts", "cps", "°C",
               "C", "min", "h", "dB", "deg", "rad", "nm"]

_unit_alt = "|".join(re.escape(u) for u in sorted(OTHER_UNITS, key=len, reverse=True))
_prefixed = r"(?:[pnuµμmkMG]?(?:Hz|Ohm|Ω|eV|V|A|s|F|S|W))"
UNIT_TOKEN = re.compile(rf"^(?:{_prefixed}|{_unit_alt})$")
BRACKET = re.compile(r"^\s*(?P<name>.*?)\s*[\(\[](?P<unit>[^\)\]]*)[\)\]]\s*$")


def split_header(header: str) -> tuple[str, str]:
    """`VDS (V)` -> (VDS, V); `Id[A]` -> (Id, A); `VDS_V` -> (VDS, V); `Imeas_VGS-1.5_uA` -> (Imeas_VGS-1.5, uA)."""
    h = str(header).strip()
    h = re.sub(r"(?<=[)\]])\.\d+$", "", h)      # "Vg (V).1": suffix added to a repeated column name
    m = BRACKET.match(h)
    if m and m.group("name"):
        return m.group("name").strip(), normalize_unit(m.group("unit").strip())
    for sep in ("_", " ", "/"):
        if sep in h:
            head, tail = h.rsplit(sep, 1)
            if head and UNIT_TOKEN.match(tail):
                return head.strip(), normalize_unit(tail)
    return h, ""


def normalize_unit(u: str) -> str:
    u = u.strip()
    if u in ("cm-1", "cm^-1", "1/cm"):
        return "cm^{-1}"
    if u in ("au", "arb. units", "arb.u.", "a. u."):
        return "a.u."
    if u.lower() == "ohm":
        return "Ω"
    if len(u) >= 2 and u[0] in ("u", "μ") and u[1:] in ("A", "V", "s", "F", "S", "W", "m"):
        return "µ" + u[1:]
    return u


def unit_base(u: str) -> tuple[float, str]:
    """`uA` -> (1e-6, 'A'); `kHz` -> (1e3, 'Hz'); unknown -> (1, u)."""
    u = normalize_unit(u)
    for base in sorted(BASE_UNITS, key=len, reverse=True):
        if u.endswith(base):
            p = u[: -len(base)]
            if p in PREFIX:
                if base == "m" and p == "":
                    return 1.0, "m"
                return PREFIX[p], base
    if u == "min":
        return 60.0, "s"
    if u == "h":
        return 3600.0, "s"
    return 1.0, u


def best_prefix(max_abs: float, base: str) -> tuple[str, float]:
    """Pick a prefix so that values fall in [1, 1000). Returns (unit, multiply_factor_from_base)."""
    if base not in ("A", "V", "s", "F", "S", "W", "Hz") or not math.isfinite(max_abs) or max_abs <= 0:
        return base, 1.0
    choices = [("p", 1e-12), ("n", 1e-9), ("µ", 1e-6), ("m", 1e-3), ("", 1.0)]
    if base == "Hz":
        choices = [("", 1.0), ("k", 1e3), ("M", 1e6), ("G", 1e9)]
    for p, f in reversed(choices):
        if max_abs / f >= 1:
            return p + base, 1.0 / f
    p, f = choices[0]
    return p + base, 1.0 / f
