"""The three modules joined: input (io) -> graph (core) -> output (export).

Input, graph and output never import each other's internals; code that needs a whole figure from a file
(the window, batch export, the command line, tests) goes through these functions. See docs/ARCHITECTURE.md.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from .core.renderer import RenderResult, draw
from .core.spec import FigureSpec
from .io.formulas import apply_formulas
from .io.loaders import read_table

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
