"""Formula columns (Origin "Set Column Values"): new columns computed from other columns (F-013).

Names you can use in an expression, for a column called `Id (A)`:
  Id          the header without its unit
  Id_A        the whole header with non-letters turned into _
  col("Id (A)")  any column by its exact header
Functions: abs sqrt exp log (= ln) log10 sin cos tan grad(y, x) diff cumsum mean median min max where clip; pi, e;
row = 1, 2, 3 ... (the row number, Origin's i).
Examples:  Id/Vd    abs(Id)*1e6    log10(abs(Id))    grad(Id, Vg)    Id/(W/L)
Formulas are applied in order, so a formula can use an earlier one. They are stored in the spec
(DataSource.formulas), so a saved figure re-computes them from the raw file.
"""
from __future__ import annotations

import re
import warnings

import numpy as np
import pandas as pd

from ..common.units import split_header

FUNCS = {
    "abs": np.abs, "sqrt": np.sqrt, "exp": np.exp, "log": np.log, "ln": np.log, "log10": np.log10,
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "pi": np.pi, "e": np.e,
    "grad": lambda y, x=None: np.gradient(np.asarray(y, float), np.asarray(x, float)) if x is not None
    else np.gradient(np.asarray(y, float)),
    "diff": lambda y: np.append(np.diff(np.asarray(y, float)), np.nan),
    "cumsum": lambda y: np.nancumsum(np.asarray(y, float)),
    "mean": np.nanmean, "median": np.nanmedian, "min": np.nanmin, "max": np.nanmax,
    "where": np.where, "clip": np.clip,
}


def identifiers(name: str) -> list[str]:
    """Python names under which a column can be used in a formula."""
    label, _ = split_header(name)
    out = []
    for cand in (label, name):
        ident = re.sub(r"\W+", "_", cand).strip("_")
        if ident and ident[0].isdigit():
            ident = "c_" + ident
        if ident and ident not in out and ident not in FUNCS:
            out.append(ident)
    return out


def env_for(df: pd.DataFrame) -> dict:
    env = dict(FUNCS)
    for c in df.columns:
        v = df[c].to_numpy(dtype=float)
        for ident in identifiers(c):
            env.setdefault(ident, v)
    env["col"] = lambda name: df[name].to_numpy(dtype=float)
    env.setdefault("row", np.arange(1, len(df) + 1, dtype=float))   # a real column called "row" wins
    return env


def evaluate(df: pd.DataFrame, expr: str) -> np.ndarray:
    if "__" in expr or "import" in expr or "lambda" in expr:
        raise ValueError("Formula may only use column names, numbers and the listed functions")
    try:
        # numeric warnings (0/0, log of negatives) give NaN/inf silently; NaN breaks the line as usual
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            out = eval(compile(expr, "<formula>", "eval"), {"__builtins__": {}}, env_for(df))  # noqa: S307
    except NameError as e:
        names = sorted({i for c in df.columns for i in identifiers(c)})
        raise ValueError(f"{e}. Columns you can use: {', '.join(names)}") from None
    out = np.asarray(out, dtype=float)
    if out.ndim == 0:
        out = np.full(len(df), float(out))
    if out.shape != (len(df),):
        raise ValueError(f"Formula result has {out.size} values, the table has {len(df)} rows")
    return out


def apply_formulas(df: pd.DataFrame, formulas: dict[str, str] | None) -> pd.DataFrame:
    if not formulas:
        return df
    out = df.copy()
    out.attrs = dict(df.attrs)
    for name, expr in formulas.items():
        out[name] = evaluate(out, expr)
    return out


def parse_lines(text: str) -> dict[str, str]:
    """`name = expression` per line -> ordered dict (blank lines and # comments ignored)."""
    out = {}
    for ln in text.splitlines():
        ln = ln.split("#", 1)[0].strip()
        if not ln:
            continue
        if "=" not in ln:
            raise ValueError(f"Missing '=' in: {ln}")
        name, expr = ln.split("=", 1)
        out[name.strip()] = expr.strip()
    return out
