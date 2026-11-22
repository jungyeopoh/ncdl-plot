"""Input module front door: a file -> format 1 (formats/dataset.py).

The rest of the program reads files only through this module:
    read_table(path, sheet)              the table with column meaning in df.attrs (first matching importer)
    read_dataset(path, sheet, formulas)  format 1: table + formula columns + a description of every column

Importers, tried in order (the first whose `matches(path)` is true reads the file):
  1. your own importers: every *.py file in ~/.ncdlplot/importers (docs/EXTENDING.md, example in
     examples/importers/). A file defines
         NAME = "My lab CSV"
         def matches(path) -> bool: ...
         def read(path, sheet=None): ...   # returns a pandas DataFrame or a formats.dataset.DataSet
     A DataFrame may say what its columns are in df.attrs["column_meta"] = {column: {"quantity": "current",
     "unit": "A", "symbol": "I_{D}", "terminal": "drain", "secondary": False}} (words from formats/vocabulary.py);
     columns without it are recognised automatically (io/columns.py).
  2. built-in: Keithley 4200A-SCS exports (io/keithley.py)
  3. built-in: tables - CSV, TXT, TSV, Excel, pasted cells (io/loaders.py)
An importer file that fails to load is skipped and reported by `problems()`; it never stops the others.
"""
from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

import pandas as pd

from ..formats.dataset import DataSet
from . import loaders
from .columns import analyze, is_matrix
from .formulas import apply_formulas

USER_DIR = Path.home() / ".ncdlplot" / "importers"
EXCEL = (".xlsx", ".xlsm", ".xls")


@dataclass
class Importer:
    name: str
    matches: Callable[[Path], bool]
    read: Callable
    origin: str = "built-in"          # or the path of the user's .py file


def _is_keithley(p: Path) -> bool:
    if p.suffix.lower() not in EXCEL:
        return False
    from . import keithley
    return keithley.is_keithley(p)


BUILTIN = [Importer("Keithley 4200A-SCS export", _is_keithley, loaders.read_table),
           Importer("Table (CSV, TXT, TSV, Excel)", lambda p: True, loaders.read_table)]

_user_cache: dict[tuple, tuple[list[Importer], list[str]]] = {}


def _load_user(folder: Path) -> tuple[list[Importer], list[str]]:
    files = sorted(folder.glob("*.py")) if folder.is_dir() else []
    key = (str(folder), tuple((f.name, f.stat().st_mtime_ns) for f in files))
    if key in _user_cache:
        return _user_cache[key]
    found, problems = [], []
    for f in files:
        try:
            spec = importlib.util.spec_from_file_location(f"ncdlplot_user_importer_{f.stem}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            missing = [n for n in ("matches", "read") if not callable(getattr(mod, n, None))]
            if missing:
                problems.append(f"{f.name}: no {' / '.join(missing)}() function")
                continue
            found.append(Importer(str(getattr(mod, "NAME", f.stem)), mod.matches, mod.read, str(f)))
        except Exception as e:  # noqa: BLE001  one broken file must not hide the others
            problems.append(f"{f.name}: {type(e).__name__}: {e}")
    _user_cache.clear()
    _user_cache[key] = (found, problems)
    return found, problems


def importers(user_dir: Path | None = None) -> list[Importer]:
    """User importers first (they win), then the built-in ones."""
    return _load_user(Path(user_dir or USER_DIR))[0] + BUILTIN


def problems(user_dir: Path | None = None) -> list[str]:
    """User importer files that could not be used, in plain words (shown in the window)."""
    return list(_load_user(Path(user_dir or USER_DIR))[1])


def importer_for(path, user_dir: Path | None = None) -> Importer:
    p = Path(path)
    for imp in importers(user_dir):
        try:
            if imp.matches(p):
                return imp
        except Exception:  # noqa: BLE001  a faulty matches() counts as "not mine"
            continue
    return BUILTIN[-1]


def read_table(path, sheet=None, user_dir: Path | None = None) -> pd.DataFrame:
    p = Path(path)
    imp = importer_for(p, user_dir)
    out = imp.read(p, sheet) if imp.origin == "built-in" else _call_user(imp, p, sheet)
    if isinstance(out, DataSet):
        out = out.to_frame()
    if not isinstance(out, pd.DataFrame) or out.empty:
        raise ValueError(f"{imp.name} returned no table for {p.name}")
    if imp.origin != "built-in":
        out.attrs.setdefault("info", {})
        out.attrs["importer"] = imp.name
    return out


def _call_user(imp: Importer, p: Path, sheet):
    try:
        return imp.read(p, sheet)
    except TypeError:                 # read(path) without a sheet argument
        return imp.read(p)


def read_dataset(path, sheet=None, formulas: dict[str, str] | None = None,
                 user_dir: Path | None = None) -> DataSet:
    path = Path(path)
    df = apply_formulas(read_table(path, sheet, user_dir), formulas)
    return DataSet(table=df, columns=analyze(df), source=path, sheet=sheet, sha256=loaders.sha256(path),
                   kind="matrix" if is_matrix(df) else "columns", info=dict(df.attrs))
