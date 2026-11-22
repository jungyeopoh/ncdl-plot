"""Format 1: what every importer hands to the graph module.

A DataSet is the measured table plus what each column means. Any importer (Keithley, plain CSV/Excel, a
user's own code) may be written however it likes, as long as it returns this:

    table    pandas DataFrame, one column per measured or computed quantity (text columns allowed for names)
    columns  one ColumnInfo per table column, same order: quantity (formats/vocabulary.py), unit, symbol,
             terminal, and hints (features) such as x_hint / y_hint / group_hint / secondary / skip / error
    source, sheet, sha256   where the numbers came from (figures re-open from it)
    kind     "columns" (curves) or "matrix" (row names = column names, e.g. a confusion matrix)
    info     free text facts for the File info tab (instrument, test name, runs, settings)

DataSet.validate() lists what is missing or inconsistent in plain words; tests call it for every importer.
ColumnInfo.role is NOT part of the importer's answer: the graph side (core/auto.py) decides x / y / group.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from .vocabulary import QUANTITIES, TERMINALS

FORMAT_VERSION = "1"
KINDS = ("columns", "matrix")
HINTS = ("x_hint", "y_hint", "group_hint", "secondary", "skip", "error", "categorical", "repeats")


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
    terminal: str | None = None   # gate / drain / ... (formats/vocabulary.py TERMINALS), when known


@dataclass
class DataSet:
    table: pd.DataFrame
    columns: list[ColumnInfo]
    source: Path | None = None
    sheet: object = None
    sha256: str = ""
    kind: str = "columns"
    info: dict = field(default_factory=dict)
    format_version: str = FORMAT_VERSION

    def copy_columns(self) -> list[ColumnInfo]:
        """Column descriptions the graph side may change (roles, user corrections) without touching these."""
        return copy.deepcopy(self.columns)

    def to_frame(self) -> pd.DataFrame:
        """The table with its column meaning in df.attrs (the form io/columns.py reads back)."""
        df = self.table.copy()
        meta = {}
        for c in self.columns:
            if c.quantity in ("unknown", "category"):
                continue
            meta[c.name] = {"quantity": c.quantity, "unit": c.unit, "symbol": c.symbol, "terminal": c.terminal,
                            "secondary": bool(c.features.get("secondary")), "skip": bool(c.features.get("skip")),
                            "group": bool(c.features.get("group_hint"))}
        df.attrs = dict(self.info)
        df.attrs["column_meta"] = meta
        xs = [c.name for c in self.columns if c.features.get("x_hint")]
        df.attrs["default_x"] = xs[0] if xs else None
        df.attrs["default_y"] = [c.name for c in self.columns if c.features.get("y_hint")]
        return df

    def column(self, name: str) -> ColumnInfo:
        return next(c for c in self.columns if c.name == name)

    def validate(self) -> list[str]:
        """Problems in plain words; an empty list means the data set follows format 1."""
        p = []
        if not isinstance(self.table, pd.DataFrame) or self.table.empty:
            p.append("table is empty or not a pandas DataFrame")
            return p
        names = [str(c) for c in self.table.columns]
        if len(set(names)) != len(names):
            p.append("column names repeat: " + ", ".join(sorted({n for n in names if names.count(n) > 1})))
        if [c.name for c in self.columns] != list(self.table.columns):
            p.append("columns must describe every table column once, in table order")
        allowed = set(QUANTITIES) | {"category"}
        for c in self.columns:
            if c.quantity not in allowed:
                p.append(f"column '{c.name}': quantity '{c.quantity}' is not in formats/vocabulary.py")
            if c.terminal is not None and c.terminal not in TERMINALS:
                p.append(f"column '{c.name}': terminal '{c.terminal}' is not in formats/vocabulary.py")
            if c.quantity != "category" and c.name in self.table and \
                    not pd.api.types.is_numeric_dtype(self.table[c.name]):
                p.append(f"column '{c.name}': numbers expected for quantity '{c.quantity}'")
        if self.kind not in KINDS:
            p.append(f"kind '{self.kind}' is not one of {KINDS}")
        if self.kind == "columns" and sum(1 for c in self.columns if c.quantity not in ("category", "unknown")) < 2 \
                and not any(c.quantity == "category" for c in self.columns):
            p.append("at least two numeric columns (an X and a Y) are needed for curves")
        return p
