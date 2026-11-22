"""Read CSV / TSV / TXT / XLSX into a DataFrame. First header row = names and units.

Instrument text files often start with metadata lines; the loader finds the block of
numeric rows and takes the row right above it as the header. Lines before it are kept
in df.attrs["preamble"]. Empty cells and NaN stay NaN so lines break there (brief 4.1).
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

_NUM = re.compile(r"^\s*[-+]?(\d+\.?\d*|\.\d+)([eE][-+]?\d+)?\s*$")
_TAGGED = re.compile(r"^\s*(DataName|DataValue)\s*[,\t]\s*")


def sha256(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_num(s: str) -> bool:
    return bool(_NUM.match(s)) or s.strip().lower() in ("nan", "")


def _split(line: str, delim: str | None) -> list[str]:
    if delim is None:
        return line.split()
    return next(csv.reader([line], delimiter=delim))


def _read_text(path: Path) -> str:
    raw = path.read_bytes()
    # Excel "Unicode text" (유니코드 텍스트) and some instruments write UTF-16
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff") or (len(raw) > 64 and raw[:400].count(b"\x00") > len(raw[:400]) // 4):
        for enc in ("utf-16", "utf-16-le", "utf-16-be"):
            try:
                return raw.decode(enc)
            except UnicodeDecodeError:
                continue
    for enc in ("utf-8-sig", "cp949", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("latin-1", errors="replace")


def read_text_table(path: str | Path) -> pd.DataFrame:
    path = Path(path)
    # "\r\r\n": a Windows file written through a text-mode writer a second time; splitlines() would put an
    # empty line after every row and the table would lose its header (found by the Windows CI run)
    lines = [ln.rstrip("\r\n") for ln in _read_text(path).replace("\r\r\n", "\n").splitlines()]
    # Keysight/Agilent EasyEXPERT export: rows tagged "DataName, ..." / "DataValue, ..." (expected layout)
    if any(_TAGGED.match(ln) and ln.lstrip().startswith("DataValue") for ln in lines[:500]):
        lines = [_TAGGED.sub("", ln) if _TAGGED.match(ln) else ln for ln in lines]
    best = None  # (n_rows, delim, start)
    for delim in (",", "\t", ";", None):
        rows = [_split(ln, delim) if ln.strip() else [] for ln in lines]
        i = 0
        while i < len(rows):
            r = rows[i]
            if len(r) >= 1 and sum(_is_num(c) for c in r) >= max(1, 0.8 * len(r)) and any(c.strip() for c in r):
                n = len(r)
                j = i
                while j < len(rows) and len(rows[j]) == n and sum(_is_num(c) for c in rows[j]) >= 0.8 * n:
                    j += 1
                if best is None or (j - i, n) > (best[0], best[3]):
                    best = (j - i, delim, i, n)
                i = max(j, i + 1)
            else:
                i += 1
    labelled = False
    if best is None or best[0] < 3:
        # B-012: "name, value(s)" rows (sample names, methods, states) -> first column is a category
        lab = _labelled_block(lines)
        if lab is not None and (best is None or lab[0] > best[0]):
            best, labelled = lab, True
    if best is None:
        raise ValueError(f"No numeric table found in {path.name}")
    nrows, delim, start, ncol = best
    rows = [_split(ln, delim) for ln in lines[start:start + nrows]]
    header = None
    if not labelled and len(rows) > 2 and not all(_is_num(c) for c in rows[0] if c.strip()) and \
            all(_is_num(c) for r in rows[1:] for c in r if c.strip()):
        # a header whose names are mostly numbers ("True \ Predicted, 0, 1, 2 ...") is still a header
        header, rows, start, nrows = [c.strip() for c in rows[0]], rows[1:], start + 1, nrows - 1
    if not labelled and ncol >= 2 and all(r and r[0].strip() and not _is_num(r[0]) for r in rows):
        labelled = True       # mostly numbers, but the first column is names (MNIST, Fashion-MNIST ...)
    n_head = 1
    if header is None and start > 0:
        h = _split(lines[start - 1], delim)
        if len(h) == ncol and not all(_is_num(c) for c in h):
            header = [c.strip() for c in h]
            above = []                         # Origin-style rows: Long Name / Units / Comments
            for back in (2, 3):
                if start - back < 0 or not lines[start - back].strip():
                    break
                r = _split(lines[start - back], delim)
                if len(r) != ncol or all(_is_num(c) for c in r if c.strip()):
                    break
                above.append([c.strip() for c in r])
            header, n_head = merge_header_rows([header] + above)
    preamble = lines[: start - (n_head if header else 0)]
    if header is None:
        header = [f"col{i + 1}" for i in range(ncol)]
    data = [[(c.strip() if labelled and i == 0 else
              float(c) if (c.strip() and c.strip().lower() != "nan" and _is_num(c)) else np.nan)
             for i, c in enumerate(r)]
            for r in rows]
    df = pd.DataFrame(data, columns=_dedupe(header))
    df.attrs["preamble"] = preamble
    df.attrs["source"] = str(path)
    return df


def _is_unit_cell(c: str) -> bool:
    from ..common.units import normalize_unit, unit_base
    c = c.strip().strip("()[]")
    if not c:
        return True
    u = normalize_unit(c)
    return len(c) <= 7 and (unit_base(u)[1] != u or u in ("V", "A", "s", "Hz", "Ω", "F", "S", "W", "%", "a.u.",
                                                          "cm^{-1}", "eV", "nm", "°C", "K", "C", "m"))


def merge_header_rows(rows: list[list[str]]) -> tuple[list[str], int]:
    """rows[0] = line right above the numbers, rows[1] the one above it, ... Finds a units row and the
    names row above it: 'Vg' over 'V' -> 'Vg (V)'. Returns the header and how many lines it used."""
    def is_units(r):
        return any(c.strip() for c in r) and all(_is_unit_cell(c) for c in r)
    for i, r in enumerate(rows[:2]):           # units directly above the numbers, or above a comments row
        if is_units(r) and i + 1 < len(rows):
            names = rows[i + 1]
            out = [f"{n} ({u.strip().strip('()[]')})" if u.strip() and n else (n or u) for n, u in zip(names, r)]
            return out, i + 2
    return rows[0], 1


def _is_labelled_row(r: list[str]) -> bool:
    return len(r) >= 2 and bool(r[0].strip()) and not _is_num(r[0]) and all(_is_num(c) for c in r[1:])


def _labelled_block(lines: list[str]):
    """Longest run of rows 'text, number, number...' with a header line above it."""
    best = None
    for delim in (",", "\t", ";"):
        rows = [_split(ln, delim) if ln.strip() else [] for ln in lines]
        i = 0
        while i < len(rows):
            if _is_labelled_row(rows[i]):
                n, j = len(rows[i]), i
                while j < len(rows) and len(rows[j]) == n and _is_labelled_row(rows[j]):
                    j += 1
                has_header = i > 0 and len(rows[i - 1]) == n and not any(_is_num(c) for c in rows[i - 1])
                if j - i >= 2 and has_header and (best is None or (j - i, n) > (best[0], best[3])):
                    best = (j - i, delim, i, n)
                i = j
            else:
                i += 1
    return best


SKIP_SHEETS = ("settings", "setting", "calc", "info", "log", "parameters", "params", "notes")


def best_sheet(xl: pd.ExcelFile) -> str:
    """The data sheet of a workbook: most numeric cells, skipping Settings/Calc-style sheets
    (Keithley 4200 exports put a Settings sheet next to the Run/Data sheet)."""
    best, score = xl.sheet_names[0], -1
    for name in xl.sheet_names:
        raw = pd.read_excel(xl, sheet_name=name, header=None, nrows=400)
        n = int(raw.apply(pd.to_numeric, errors="coerce").notna().sum().sum())
        if name.strip().lower() in SKIP_SHEETS:
            n //= 10
        if n > score:
            best, score = name, n
    return best


def read_excel_table(path: str | Path, sheet=None) -> pd.DataFrame:
    path = Path(path)
    xl = pd.ExcelFile(path)
    sheet = best_sheet(xl) if sheet is None else sheet
    raw = pd.read_excel(xl, sheet_name=sheet, header=None)
    raw, clock_cols = _excel_clock_cells(raw)
    # same rule as text: header = row above the first mostly numeric row
    numeric = raw.apply(lambda r: pd.to_numeric(r, errors="coerce").notna().sum(), axis=1)
    width = raw.notna().sum(axis=1)
    start = next((i for i in range(len(raw)) if width[i] and numeric[i] >= 0.8 * width[i]), None)
    label_col = None
    if start is None:
        # B-012: "name | value(s)" rows -> the text column becomes a category axis
        first = raw.notna().idxmax(axis=1)
        lab = [i for i in range(len(raw)) if width[i] >= 2 and numeric[i] == width[i] - 1
               and isinstance(raw.iat[i, first[i]], str)]
        if len(lab) >= 2 and lab[0] > 0:
            start, label_col = lab[0], raw.columns[first[lab[0]]]
    start = start or 0
    if label_col is None:     # numbers with a first column of names
        data = raw.iloc[start:]
        filled = [c for c in raw.columns if data[c].notna().any()]
        if len(filled) >= 2 and data[filled[0]].dropna().map(lambda v: isinstance(v, str)).all():
            label_col = filled[0]
    header = [str(c) for c in raw.iloc[start - 1]] if start > 0 else [f"col{i + 1}" for i in range(raw.shape[1])]
    n_head = 1
    if start > 1:                              # Origin-style Long Name / Units / Comments rows
        def cells(i):
            return ["" if pd.isna(v) else str(v).strip() for v in raw.iloc[i]]
        rows = [cells(start - 1)] + [cells(start - b) for b in (2, 3) if start - b >= 0]
        header, n_head = merge_header_rows(rows)
    df = raw.iloc[start:].apply(pd.to_numeric, errors="coerce")
    if label_col is not None:
        df[label_col] = raw.iloc[start:][label_col].map(lambda v: str(v).strip() if pd.notna(v) else np.nan)
    df.columns = _dedupe(header)
    df = df.loc[:, df.notna().any()].reset_index(drop=True)
    df.attrs["preamble"] = [" ".join(str(v) for v in raw.iloc[i] if pd.notna(v)) for i in range(max(start - n_head, 0))]
    df = df.rename(   # B-039: date/time cells were turned into elapsed seconds
        columns={n: f"{n} (s)" for n in df.columns
                            if n in _clock_names(raw, clock_cols, start, header) and not str(n).endswith("(s)")})
    df.attrs["source"] = f"{path}#{sheet}"
    df.attrs["sheet"] = sheet
    df.attrs["sheets"] = list(xl.sheet_names)
    return df


def _excel_clock_cells(raw: pd.DataFrame):
    """Date/time cells -> seconds (datetimes from the first one, times of day as h*3600+m*60+s)."""
    import datetime as dt
    cols = []
    for c in raw.columns:
        v = raw[c]
        is_dt = v.map(lambda x: isinstance(x, (pd.Timestamp, dt.datetime)))
        is_t = v.map(lambda x: isinstance(x, dt.time))
        if is_dt.sum() >= 3:
            t0 = v[is_dt].iloc[0]
            raw.loc[is_dt, c] = v[is_dt].map(lambda x: (pd.Timestamp(x) - pd.Timestamp(t0)).total_seconds())
            cols.append(c)
        elif is_t.sum() >= 3:
            raw.loc[is_t, c] = v[is_t].map(lambda x: x.hour * 3600 + x.minute * 60 + x.second + x.microsecond / 1e6)
            cols.append(c)
    return raw, cols


def _clock_names(raw, clock_cols, start, header) -> set:
    idx = list(raw.columns)
    return {header[idx.index(c)] for c in clock_cols if idx.index(c) < len(header)}


_KEITHLEY_CACHE: dict[tuple, object] = {}


def clock_to_seconds(df: pd.DataFrame) -> pd.DataFrame:
    """B-039: date/time text ('2026-11-22 10:00:05', '00:01:23') -> elapsed seconds from the first row."""
    for c in list(df.columns):
        v = df[c]
        if pd.api.types.is_numeric_dtype(v) or v.dropna().empty:
            continue
        txt = v.dropna().astype(str).str.strip()
        # only real clock text: a time of day (10:00:05) or a date with a 4-digit year; device names such as
        # "1-2" or "3-1" would otherwise parse as dates
        if not txt.str.contains(r"\d:\d{2}|\d{4}[-/.]\d{1,2}[-/.]\d{1,2}", regex=True).all():
            continue
        sec = None
        if txt.str.fullmatch(r"\d{1,3}:\d{2}(:\d{2}(\.\d+)?)?").all():
            t = pd.to_timedelta(txt.where(txt.str.count(":") == 2, "00:" + txt), errors="coerce")
            sec = t.dt.total_seconds()
        else:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                t = pd.to_datetime(txt, errors="coerce")
            if t.notna().mean() > 0.9:
                sec = (t - t.dropna().iloc[0]).dt.total_seconds()
        if sec is not None and sec.notna().mean() > 0.9:
            out = pd.Series(np.nan, index=df.index)
            out[sec.index] = sec
            name = str(c) if re.search(r"\(s\)\s*$", str(c)) else f"{c} (s)"
            df[c] = out
            df = df.rename(columns={c: name})
    return df


def read_table(path: str | Path, sheet=None) -> pd.DataFrame:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm", ".xls"):
        from . import keithley
        if keithley.is_keithley(path):   # B-016: runs, settings and column meaning from the test setup
            key = (str(path.resolve()), path.stat().st_mtime_ns)
            if key not in _KEITHLEY_CACHE:
                _KEITHLEY_CACHE.clear()
                _KEITHLEY_CACHE[key] = keithley.read_keithley(path)
            return keithley.to_frame(_KEITHLEY_CACHE[key], sheet if isinstance(sheet, str) else None)
        return clock_to_seconds(read_excel_table(path, sheet))
    return clock_to_seconds(read_text_table(path))


PASTE_DIR = Path.home() / ".ncdlplot" / "pasted"


def save_pasted(text: str, folder: Path | None = None) -> Path:
    """B-011: tab-separated cells from Excel -> a .tsv file (checked readable) in ~/.ncdlplot/pasted."""
    import datetime
    folder = folder or PASTE_DIR
    folder.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    p = folder / f"pasted_{stamp}.tsv"
    n = 2
    while p.exists():
        p = folder / f"pasted_{stamp}_{n}.tsv"
        n += 1
    p.write_text(text.replace("\r\n", "\n").replace("\r", "\n"), encoding="utf-8")
    try:
        read_text_table(p)
    except ValueError:
        p.unlink()
        raise ValueError("The pasted cells contain no numeric table (copy a header row and number columns).")
    return p


def read_clipboard_text(text: str) -> pd.DataFrame:
    """Text copied from Excel (tab separated) -> DataFrame."""
    tmp = io.StringIO(text)
    p = Path("clipboard.tsv")
    lines = tmp.getvalue()
    import tempfile
    with tempfile.NamedTemporaryFile("w", suffix=".tsv", delete=False, encoding="utf-8") as f:
        f.write(lines)
    df = read_text_table(f.name)
    df.attrs["source"] = str(p)
    return df


def _dedupe(names: list[str]) -> list[str]:
    seen: dict[str, int] = {}
    out = []
    for n in names:
        n = n if n and n.lower() != "nan" else "col"
        if n in seen:
            seen[n] += 1
            out.append(f"{n}.{seen[n]}")
        else:
            seen[n] = 0
            out.append(n)
    return out
