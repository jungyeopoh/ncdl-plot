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
  2. your format files, no code: every *.json file in ~/.ncdlplot/formats (example in examples/formats/):
     which files it is for ("match") and what each column means ("columns"); the table is read by the
     built-in reader. Schema in `FormatFile` below.
  3. built-in: Keithley 4200A-SCS exports (io/keithley.py)
  4. built-in: tables - CSV, TXT, TSV, Excel, pasted cells (io/loaders.py)
An importer or format file that fails to load is skipped and reported by `problems()`; it never stops the others.
"""
from __future__ import annotations

import importlib.util
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Union

import pandas as pd
from pydantic import BaseModel, ConfigDict, ValidationError

from ..formats.dataset import DataSet
from . import loaders
from .columns import analyze, is_matrix
from .formulas import apply_formulas
from ..common.units import split_header
from ..formats.vocabulary import QUANTITIES, TERMINALS

USER_DIR = Path.home() / ".ncdlplot" / "importers"
FORMATS_DIR = Path.home() / ".ncdlplot" / "formats"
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


# ---------------------------------------------------------------- format files (no code)
class FormatMatch(BaseModel):
    """Which files a format file is for. Every given test must pass."""
    model_config = ConfigDict(extra="forbid")
    extension: Optional[Union[str, list[str]]] = None      # ".csv" or [".csv", ".txt"]
    name: Optional[str] = None                              # regular expression on the file name
    first_line: Optional[str] = None                        # the first non-empty line starts with this
    header_has: list[str] = []                              # these column names are all in the table


class FormatColumn(BaseModel):
    """What one column is (words from formats/vocabulary.py)."""
    model_config = ConfigDict(extra="forbid")
    quantity: str
    unit: str = ""
    symbol: Optional[str] = None                            # axis notation, e.g. V_{GS}
    terminal: Optional[str] = None
    x: bool = False                                         # plot against this column by default
    y: bool = False                                         # plot this column by default
    secondary: bool = False                                 # drawn like gate leakage (dashed, run colour)
    group: bool = False                                     # one curve per value (run, cycle, V_G step)
    skip: bool = False                                      # never plotted automatically


class FormatFile(BaseModel):
    """A no-code importer: the built-in reader + what the columns mean. Column keys match the column name
    exactly, case-insensitively, by the name without its unit ("Vg" for "Vg (V)"), or "re:<expression>"."""
    model_config = ConfigDict(extra="forbid")
    schema_version: int = 1
    name: str
    match: FormatMatch
    columns: dict[str, FormatColumn]
    info: dict = {}


def _first_line(p: Path) -> str:
    try:
        with open(p, encoding="utf-8-sig", errors="ignore") as f:
            for line in f:
                if line.strip():
                    return line.strip()
    except OSError:
        pass
    return ""


def _find_column(key: str, names: list[str]) -> Optional[str]:
    if key.startswith("re:"):
        rx = re.compile(key[3:], re.I)
        return next((n for n in names if rx.search(n)), None)
    for test in (lambda n: n == key, lambda n: n.lower() == key.lower(),
                 lambda n: split_header(n)[0].strip().lower() == key.strip().lower()):
        hit = next((n for n in names if test(n)), None)
        if hit is not None:
            return hit
    return None


def _format_importer(ff: FormatFile, origin: str) -> Importer:
    exts = [ff.match.extension] if isinstance(ff.match.extension, str) else (ff.match.extension or [])
    exts = [e.lower() if e.startswith(".") else "." + e.lower() for e in exts]

    def matches(p: Path) -> bool:
        if exts and p.suffix.lower() not in exts:
            return False
        if ff.match.name and not re.search(ff.match.name, p.name, re.I):
            return False
        if ff.match.first_line and not _first_line(p).lower().startswith(ff.match.first_line.lower()):
            return False
        if ff.match.header_has:
            names = [str(c) for c in loaders.read_table(p).columns]
            if any(_find_column(k, names) is None for k in ff.match.header_has):
                return False
        return True

    def read(p: Path, sheet=None) -> pd.DataFrame:
        df = loaders.read_table(p, sheet)
        names = [str(c) for c in df.columns]
        meta, xs, ys = {}, [], []
        for key, col in ff.columns.items():
            name = _find_column(key, names)
            if name is None:
                continue
            meta[name] = {"quantity": col.quantity, "unit": col.unit, "symbol": col.symbol,
                          "terminal": col.terminal, "secondary": col.secondary, "skip": col.skip,
                          "group": col.group}
            if col.x:
                xs.append(name)
            if col.y:
                ys.append(name)
        df.attrs["column_meta"] = meta
        df.attrs["default_x"] = xs[0] if xs else None
        df.attrs["default_y"] = ys
        df.attrs["info"] = dict(df.attrs.get("info") or {}) | dict(ff.info)
        return df

    return Importer(ff.name, matches, read, origin)


def _load_format_file(f: Path) -> Importer:
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"not valid JSON (line {e.lineno}: {e.msg})") from None
    if isinstance(d, dict) and isinstance(d.get("schema_version"), int) and d["schema_version"] > 1:
        raise ValueError(f"made by a newer NCDL Plot (format file version {d['schema_version']}); update the program")
    try:
        ff = FormatFile.model_validate(d)
    except ValidationError as e:
        err = e.errors()[0]
        raise ValueError(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}") from None
    bad = [f"'{k}': quantity '{c.quantity}'" for k, c in ff.columns.items() if c.quantity not in QUANTITIES] + \
          [f"'{k}': terminal '{c.terminal}'" for k, c in ff.columns.items() if c.terminal and c.terminal not in TERMINALS]
    if bad:
        raise ValueError("not in formats/vocabulary.py: " + ", ".join(bad))
    return _format_importer(ff, str(f))


def _load_user(folder: Path, formats_dir: Path | None = None) -> tuple[list[Importer], list[str]]:
    formats_dir = Path(formats_dir) if formats_dir else (folder.parent / "formats" if folder != USER_DIR
                                                         else FORMATS_DIR)
    files = sorted(folder.glob("*.py")) if folder.is_dir() else []
    jsons = sorted(formats_dir.glob("*.json")) if formats_dir.is_dir() else []
    key = (str(folder), str(formats_dir), tuple((f.name, f.stat().st_mtime_ns) for f in files + jsons))
    if key in _user_cache:
        return _user_cache[key]
    found, problems = [], []
    for f in jsons:                           # format files come after code importers (code wins)
        try:
            found.append(_load_format_file(f))
        except Exception as e:  # noqa: BLE001
            problems.append(f"{f.name}: {e}")
    code = []
    for f in files:
        try:
            spec = importlib.util.spec_from_file_location(f"ncdlplot_user_importer_{f.stem}", f)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            missing = [n for n in ("matches", "read") if not callable(getattr(mod, n, None))]
            if missing:
                problems.append(f"{f.name}: no {' / '.join(missing)}() function")
                continue
            code.append(Importer(str(getattr(mod, "NAME", f.stem)), mod.matches, mod.read, str(f)))
        except Exception as e:  # noqa: BLE001  one broken file must not hide the others
            problems.append(f"{f.name}: {type(e).__name__}: {e}")
    found = code + found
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
