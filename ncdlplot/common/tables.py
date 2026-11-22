"""Table operations used on both sides of the data set format: category columns and row conditions."""
from __future__ import annotations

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
