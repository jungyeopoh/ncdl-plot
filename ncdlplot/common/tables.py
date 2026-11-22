"""Table operations used on both sides of the data set format: category columns, row conditions and the
shape of a column of numbers."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd


def is_categorical(df: pd.DataFrame, col: str) -> bool:
    """B-012: a text column (sample names, methods, states) is a category axis."""
    if col not in df.columns:
        return False
    v = df[col]
    if pd.api.types.is_numeric_dtype(v):
        return False
    if v.dropna().nunique() > 40:          # hundreds of different texts are not categories
        return False
    return bool(pd.to_numeric(v.dropna(), errors="coerce").isna().any())


def categories(df: pd.DataFrame, col: str) -> list[str]:
    """Category names in order of first appearance."""
    out: list[str] = []
    for v in df[col].dropna().astype(str):
        if v not in out:
            out.append(v)
    return out


def row_mask(df: pd.DataFrame, conds) -> np.ndarray:
    """Rows that meet every condition (objects with .col, .op, .value, .tol, e.g. spec.Condition)."""
    m = np.ones(len(df), dtype=bool)
    for c in conds:
        if isinstance(c.value, str):            # text column: device / sample names
            eq = (df[c.col].astype(str).str.strip() == c.value.strip()).to_numpy()
            m &= eq if c.op == "==" else ~eq
            continue
        v = df[c.col].to_numpy(dtype=float)
        if c.op == "==":
            m &= np.isclose(v, c.value, atol=c.tol, rtol=0)
        elif c.op == "!=":
            m &= ~np.isclose(v, c.value, atol=c.tol, rtol=0)
        elif c.op == "<":
            m &= v < c.value - c.tol
        elif c.op == "<=":
            m &= v <= c.value + c.tol
        elif c.op == ">":
            m &= v > c.value + c.tol
        elif c.op == ">=":
            m &= v >= c.value - c.tol
    return m


def features(v: np.ndarray) -> dict:
    """Shape of a column of numbers: sweep, monotonic, repeating, blocks (series steps), decades, sign ..."""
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
