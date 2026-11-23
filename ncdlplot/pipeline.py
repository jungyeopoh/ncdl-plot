"""The three modules joined: input (io) -> graph (core) -> output (export).

Input, graph and output never import each other's internals; code that needs a whole figure from a file
(the window, batch export, the command line, tests) goes through these functions. See docs/ARCHITECTURE.md.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .core import auto
from .core.renderer import RenderResult, draw
from .core.spec import FigureSpec, Size
from .io.columns import analyze
from .io.formulas import apply_formulas
from .io.importers import read_dataset, read_table

_cache: dict[tuple, pd.DataFrame] = {}


def load_tables(spec: FigureSpec, base_dir: str | Path = ".") -> dict[str, pd.DataFrame]:
    """Read every data source a spec names (relative paths from base_dir) and add its formula columns."""
    out = {}
    for key, src in spec.data.items():
        p = Path(src.path)
        if not p.is_absolute():
            p = Path(base_dir) / p
        ck = (str(p.resolve()), p.stat().st_mtime_ns, str(src.sheet), tuple(src.formulas.items()))
        if ck not in _cache:
            _cache[ck] = apply_formulas(read_table(p, src.sheet), src.formulas)
        out[key] = _cache[ck]
    return out


def render(spec: FigureSpec, base_dir: str | Path = ".", tables: dict | None = None) -> RenderResult:
    """Figure spec -> drawn figure, reading the data files it names unless tables are given."""
    return draw(spec, tables if tables is not None else load_tables(spec, base_dir))


def auto_spec(path, sheet=None, x: str | None = None, y: list[str] | None = None, group: str | None = None,
              xlog: bool | None = None, ylog: bool | None = None, quantities: dict[str, str] | None = None,
              size: Size | None = None, y2: list[str] | None = None, y2log: bool | None = None,
              formulas: dict[str, str] | None = None) -> FigureSpec:
    """A file -> a ready-to-plot spec (input module, then the automatic recipe of the graph module)."""
    return auto.auto_spec(read_dataset(path, sheet, formulas), x=x, y=y, group=group, xlog=xlog, ylog=ylog,
                          quantities=quantities, size=size, y2=y2, y2log=y2log, formulas=formulas)


def matrix_spec(path, sheet=None, size: Size | None = None) -> FigureSpec:
    """A whole table as a colour map (cells = values)."""
    return auto.matrix_spec(read_dataset(path, sheet), size)


def describe(path, sheet=None) -> str:
    """One line per column: what it is and the role the automatic recipe gives it (command line `describe`)."""
    df = read_table(path, sheet)
    cols = auto.assign_roles(analyze(df))
    lines = [f"{'column':28} {'quantity':12} {'unit':8} {'role':9} conf  shape"]
    for c in cols:
        shape = ",".join(k for k in ("sweep", "round_trip", "monotonic", "blocks", "constant", "flag")
                         if c.features.get(k))
        lines.append(f"{c.name[:28]:28} {c.quantity:12} {c.unit:8} {c.role:9} {c.confidence:4.2f}  {shape}"
                     f"  {c.features.get('decades', 0):.1f} dec")
    return "\n".join(lines)
