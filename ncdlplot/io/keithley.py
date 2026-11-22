"""Keithley 4200A-SCS (KITE / Clarius) Excel exports.

Layout of one exported test (.xls or .xlsx):
  Data              first run (initial run / cycle 1), header row = Keithley names (AI, AV, GateV, DrainI, ...)
  Append<n>         later runs appended to the same test (Settings calls the last one "Latest Run")
  Cycle<n>          cycles 2..n of a cycled test (Data = cycle 1)
  Calc              formulas (usually empty in exports)
  Settings          one block per run: test name, mode, then a terminal table (Device Terminal / Name /
                    Forcing Function / Measure I / Measure V ...); PMU tests have Terminal / Amplitude ...

`read_keithley(path)` returns the runs plus per-column meaning (quantity, unit, axis symbol) and the
default X / Y taken from the test setup (the swept terminal is X; the measured counterpart is Y), so the
detector does not have to guess from names like AI / AV / ASMIHI.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

RUN_SHEET = re.compile(r"^(Append|Cycle)(\d+)$")
FET_TERMINALS = {"gate": "G", "drain": "D", "source": "S", "sub": "B", "bulk": "B", "substrate": "B"}
MAX_GROUP_RUNS = 12   # up to this many runs become separate series; more are drawn as one broken line
INDEX_COL = "Pulse"   # added for PMU spot-mean tables that have no index column
ALL_RUNS, LATEST_RUN = "All runs", "Latest run"   # run choices offered in the GUI sheet box (B-029)


@dataclass
class KeithleyFile:
    path: Path
    test_name: str
    runs: list[tuple[str, pd.DataFrame]]
    settings: dict[str, str]
    terminals: list[dict[str, str]]           # one dict per terminal column of the Settings table
    run_kind: str = "Run"                      # "Run" (Append sheets) or "Cycle"
    meta: dict[str, dict] = field(default_factory=dict)
    default_x: str | None = None
    default_y: list[str] = field(default_factory=list)
    add_index: bool = False


# ---------------------------------------------------------------- reading
def _sheets(path: Path) -> dict[str, list[list]]:
    """All sheets as lists of rows (strings / floats). xlrd for .xls, openpyxl for .xlsx."""
    if path.suffix.lower() == ".xls":
        import xlrd
        with open(os.devnull, "w") as dn:   # KITE files trip harmless OLE size warnings
            book = xlrd.open_workbook(str(path), logfile=dn, on_demand=True)
            out = {}
            for name in book.sheet_names():
                s = book.sheet_by_name(name)
                out[name] = [s.row_values(r) for r in range(s.nrows)]
            book.release_resources()
        return out
    xl = pd.ExcelFile(path)
    return {n: pd.read_excel(xl, sheet_name=n, header=None).fillna("").values.tolist() for n in xl.sheet_names}


def sheet_names(path: str | Path) -> list[str]:
    path = Path(path)
    if path.suffix.lower() == ".xls":
        import xlrd
        with open(os.devnull, "w") as dn:
            return xlrd.open_workbook(str(path), logfile=dn, on_demand=True).sheet_names()
    return pd.ExcelFile(path).sheet_names


def is_keithley(path: str | Path) -> bool:
    path = Path(path)
    if path.suffix.lower() not in (".xls", ".xlsx"):
        return False
    try:
        names = sheet_names(path)
    except Exception:
        return False
    return "Data" in names and "Settings" in names


def _parse_settings(rows: list[list]) -> tuple[dict[str, str], list[dict[str, str]]]:
    """First (latest) block of the Settings sheet -> scalar settings + terminal table."""
    scalars: dict[str, str] = {}
    terms: list[dict[str, str]] = []
    header_keys = ("Device Terminal", "Terminal")
    seps = 0
    for r in rows:
        cells = [str(c).strip() for c in r]
        if not cells or not cells[0]:
            continue
        if cells[0].startswith("====="):
            seps += 1
            if seps > 2:          # next run's block starts
                break
            continue
        key, vals = cells[0], [c for c in cells[1:]]
        if key in header_keys and not terms:
            terms = [{"terminal": v} for v in vals if v]
            continue
        if terms and len(vals) >= len(terms):
            for t, v in zip(terms, vals):
                t[key] = v
        elif vals and vals[0]:
            scalars.setdefault(key, vals[0])
    return scalars, terms


def _frame(rows: list[list]) -> pd.DataFrame:
    if not rows:
        return pd.DataFrame()
    header = [str(c).strip() or f"col{i + 1}" for i, c in enumerate(rows[0])]
    df = pd.DataFrame(rows[1:], columns=header).apply(pd.to_numeric, errors="coerce")   # '#REF' -> NaN
    return df.loc[:, df.notna().any()].dropna(how="all").reset_index(drop=True)


def read_keithley(path: str | Path) -> KeithleyFile:
    path = Path(path)
    sheets = _sheets(path)
    scalars, terms = _parse_settings(sheets.get("Settings", []))
    runs = [("Data", _frame(sheets["Data"]))]
    extra = sorted((int(m.group(2)), m.group(1), n) for n in sheets if (m := RUN_SHEET.match(n)))
    runs += [(n, _frame(sheets[n])) for _, _, n in extra]
    runs = [(n, d) for n, d in runs if not d.empty]
    kind = "Cycle" if any(k == "Cycle" for _, k, _ in extra) else "Run"
    kf = KeithleyFile(path, scalars.get("Test Name", path.stem), runs, scalars, terms, kind)
    _classify(kf)
    return kf


# ---------------------------------------------------------------- meaning of columns
def _terminal_names(kf: KeithleyFile) -> set[str]:
    names = set()
    for t in kf.terminals:
        names.add(t.get("terminal", ""))
        n = t.get("Name", "")
        if n and n != "N/A":
            names.add(n[:-1] if n[-1:] in "VI" else n)
        if t.get("Instrument", "").upper().startswith("SMU"):
            names.add(t["Instrument"])
    return {n for n in names if n}


def _term_info(kf: KeithleyFile, term: str) -> dict[str, str]:
    for t in kf.terminals:
        n = t.get("Name", "")
        if term in (t.get("terminal"), t.get("Instrument"), n[:-1] if n[-1:] in "VI" else n):
            return t
    return {}


def _sym(q: str, term: str, single: bool) -> str:
    sub = FET_TERMINALS.get(term.lower())
    if sub:
        return f"{q}_{{{sub}}}"
    return q if single else f"{q}_{{{term}}}"


def column_meta(col: str, kf: KeithleyFile, single: bool) -> dict:
    """quantity / unit / axis symbol / terminal for one Keithley column name."""
    terms = _terminal_names(kf)
    if m := re.match(r"^(?P<t>[A-Za-z0-9]+?)_T$", col):
        return {"quantity": "time", "unit": "s", "symbol": "t", "terminal": m["t"], "kind": "pmu_time"}
    if m := re.match(r"^(?P<t>[A-Za-z0-9]+?)(?:WFM|SM)(?P<q>[VI])(?:HI|LO)?$", col):
        q = "voltage" if m["q"] == "V" else "current"
        return {"quantity": q, "unit": "V" if q == "voltage" else "A", "symbol": _sym(m["q"], m["t"], single),
                "terminal": m["t"], "kind": "pmu"}
    if col.lower() in ("time", "t"):
        return {"quantity": "time", "unit": "s", "symbol": "Time", "kind": "time"}
    if m := re.match(r"^(?P<t>.+?)(?P<q>[VI])$", col):
        if m["t"] in terms or m["t"].lower() in FET_TERMINALS or re.match(r"^SMU\d$", m["t"]):
            q = "voltage" if m["q"] == "V" else "current"
            return {"quantity": q, "unit": "V" if q == "voltage" else "A", "symbol": _sym(m["q"], m["t"], single),
                    "terminal": m["t"], "kind": "smu"}
    formula = {"G": ("conductance", "S", "G"), "R": ("resistance", "Ω", "R"), "CURR": ("current", "A", "I")}
    if col.upper() in formula:
        q, u, s = formula[col.upper()]
        return {"quantity": q, "unit": u, "symbol": s, "kind": "formula"}
    return {}


def _num(s) -> float | None:
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _forced(t: dict) -> str:
    """'V', 'I' or '' : what the terminal forces (Voltage Sweep / Current Bias ...)."""
    f = t.get("Forcing Function", "").lower()
    if f.startswith("voltage"):
        return "V"
    if f.startswith("current"):
        return "I"
    return ""


def _classify(kf: KeithleyFile) -> None:
    df = kf.runs[0][1] if kf.runs else pd.DataFrame()
    cols = list(df.columns)
    # one measuring terminal (AI/AV, PMU A only) -> plain V / I symbols; several -> V_{A}, I_{B}
    raw = {}
    for c in cols:
        m0 = column_meta(c, kf, single=False)
        if m0.get("terminal") and m0["kind"] in ("smu", "pmu"):
            raw.setdefault(m0["terminal"], []).append(c)
    single = len(raw) <= 1
    kf.meta = {c: column_meta(c, kf, single) for c in cols}
    kf.meta = {c: m for c, m in kf.meta.items() if m}
    for c in cols:   # integer index columns (pulse number written by a formula)
        if c not in kf.meta:
            v = df[c].to_numpy(dtype=float)
            v = v[np.isfinite(v)]
            if v.size > 3 and np.all(np.abs(v - np.round(v)) < 1e-9) and np.all(np.diff(v) > 0):
                label = "Pulse Number" if "pulse" in kf.test_name.lower() else "Number"
                kf.meta[c] = {"quantity": "count", "unit": "", "symbol": label, "kind": "index"}
    # PMU spot means (one row per pulse) without an index column: add the pulse number
    has_index = any(m.get("kind") in ("index", "time", "pmu_time") for m in kf.meta.values())
    if not has_index and any(re.search(r"SM[VI]", c) for c, m in kf.meta.items() if m.get("kind") == "pmu"):
        kf.add_index = True
        kf.meta[INDEX_COL] = {"quantity": "count", "unit": "", "symbol": "Pulse Number", "kind": "index"}
        cols.append(INDEX_COL)
    # X: the master sweep column, else time, else an index column
    x = None
    for t in kf.terminals:
        if "sweep" in t.get("Forcing Function", "").lower() and t.get("Master/Slave", "Master") != "N/A":
            name = t.get("Name", "")
            if name in cols:
                x = name
                if t.get("Master/Slave") == "Master":
                    break
    pmu_t = [c for c, m in kf.meta.items() if m.get("kind") == "pmu_time"]
    t_col = next((c for c, m in kf.meta.items() if m.get("kind") == "time"), None)
    if x is not None and t_col is not None:
        from ..common.tables import features
        f = features(df[x].to_numpy(dtype=float))
        if f.get("unique", 99) <= 8 and not f.get("monotonic"):
            x = None          # a list of a few pulse levels (reservoir input) is read against time, not as X
    if x is None:
        x = next((c for c, m in kf.meta.items() if m.get("kind") == "time"), None) or \
            (pmu_t[0] if pmu_t else None) or next((c for c, m in kf.meta.items() if m.get("kind") == "index"), None)
    for c in pmu_t[1:]:   # B_T repeats A_T
        if x in cols and np.allclose(df[c].to_numpy(float), df[x].to_numpy(float), equal_nan=True):
            kf.meta[c]["skip"] = True
    kf.default_x = x
    # Y: what the setup measures (not what it forces); formulas (G, R) stay available but are not default
    ys = []
    # PMU drive level per channel: pulse amplitude or a DC base (a read bias is often the base)
    amp = {t.get("terminal"): abs(_num(t.get("Amplitude")) or 0) + abs(_num(t.get("Base")) or 0)
           for t in kf.terminals if "Amplitude" in t}
    sensing = {t for t, a in amp.items() if a == 0}
    forcing = {t for t, a in amp.items() if a}
    fet = any(k.lower() in FET_TERMINALS for k in _terminal_names(kf))
    gate: list[str] = []
    for c, m in kf.meta.items():
        if c == x or m.get("skip") or m.get("kind") not in ("smu", "pmu"):
            continue
        info = _term_info(kf, m.get("terminal", ""))
        q = "V" if m["quantity"] == "voltage" else "I"
        term = m.get("terminal", "")
        if m["kind"] == "pmu":
            # PMU measures V and I on every channel. Default: current of the sensing channel (amplitude 0)
            # when another channel drives the pulses, and the driving channel's voltage (right axis).
            if q == "V" and term in sensing:
                continue
            if q == "I" and sensing and forcing and term not in sensing:
                continue
            ys.append(c)
        elif _forced(info) != q:
            if fet and q == "I" and term.lower() == "gate":
                m["secondary"] = True     # F-017 (PI): gate leakage drawn too, |I_G| dashed on the I_D axis
                gate.append(c)
                continue
            ys.append(c)
    kf.default_y = ys + gate          # primary (I_D) first: it sets the axis and the colours


def settings_lines(kf: KeithleyFile) -> list[str]:
    """Readable test setup for the GUI's File info tab (B-031): test, then one line per active terminal."""
    s = kf.settings
    head = f"Test {kf.test_name}"
    extra = [s[k] for k in ("Mode", "Pulse Mode") if s.get(k)]
    if extra:
        head += f" ({', '.join(extra)})"
    if s.get("Last Executed"):
        head += f", last run {s['Last Executed']}"
    lines = [head, f"{len(kf.runs)} run(s): " + ", ".join(n for n, _ in kf.runs[:12]) + (" ..." if len(kf.runs) > 12 else "")]
    timing = [f"{k.lower()} {s[k]} s" for k in ("Period", "Pulse Width", "Rise Time", "Fall Time") if s.get(k)]
    if timing:
        lines.append("Pulse timing: " + ", ".join(timing))

    def val(t, k, unit=""):
        v = t.get(k, "")
        return "" if v in ("", "N/A") else f"{v}{unit}"

    for t in kf.terminals:
        f = t.get("Forcing Function", "")
        if not f or f == "Common":
            continue
        who = t.get("terminal", "")
        ids = [x for x in (t.get("Instrument"), t.get("Name")) if x and x != "N/A"]
        unit = " A" if f.lower().startswith("current") else " V"
        parts = [f]
        if "Amplitude" in t:
            parts.append(f"base {val(t, 'Base', ' V')}, amplitude {val(t, 'Amplitude', ' V')}")
        else:
            a, b, st = val(t, "Start/Level", unit), val(t, "Stop", unit), val(t, "Step", unit)
            parts.append(f"{a} -> {b}, step {st}" if b else a)
        if val(t, "Compliance"):
            parts.append(f"compliance {t['Compliance']}{' V' if unit == ' A' else ' A'}")
        if t.get("Dual Sweep Mode") == "Enabled":
            parts.append("dual sweep")
        lines.append(f"{who} ({', '.join(ids)}): " + ", ".join(p for p in parts if p.strip(", ")))
    return lines


def to_frame(kf: KeithleyFile, sheet: str | None = None) -> pd.DataFrame:
    """One table for the detector/renderer. `sheet` picks one run ("Data", "Append2", "Latest run");
    None or "All runs" = all runs.

    2..12 runs -> long format with a `Run` / `Cycle` column (one series per run).
    More runs  -> runs stacked with an empty row between them (one line that breaks between runs).
    """
    runs = kf.runs
    if sheet == LATEST_RUN:
        runs = kf.runs[-1:]
    elif sheet not in (None, ALL_RUNS):
        runs = [r for r in kf.runs if r[0] == sheet] or kf.runs[:1]
    if kf.add_index:
        runs = [(n, d.assign(**{INDEX_COL: np.arange(1.0, len(d) + 1)})) for n, d in runs]
    if len(runs) == 1:
        df = runs[0][1].copy()
    elif len(runs) <= MAX_GROUP_RUNS:
        df = pd.concat([d.assign(**{kf.run_kind: float(i + 1)}) for i, (_, d) in enumerate(runs)],
                       ignore_index=True)
    else:
        blank = pd.DataFrame([[np.nan] * len(runs[0][1].columns)], columns=runs[0][1].columns)
        parts = []
        for _, d in runs:
            parts += [d, blank]
        df = pd.concat(parts[:-1], ignore_index=True)
    meta = {c: m for c, m in kf.meta.items() if c in df.columns}
    if kf.run_kind in df.columns:
        meta[kf.run_kind] = {"quantity": "count", "unit": "", "symbol": kf.run_kind, "kind": "run", "group": True}
    df.attrs.update({
        "source": f"{kf.path}" + (f"#{sheet}" if sheet else ""),
        "preamble": [f"Keithley 4200 test {kf.test_name}: {len(kf.runs)} run(s) " +
                     ", ".join(n for n, _ in kf.runs[:6]) + (" ..." if len(kf.runs) > 6 else "")],
        "column_meta": meta,
        "default_x": kf.default_x,
        "default_y": [c for c in kf.default_y if c in df.columns],
        "instrument": "Keithley 4200A-SCS",
        "info": settings_lines(kf),
        "runs": [n for n, _ in kf.runs],
        # B-029: the GUI sheet box lists run choices, not the raw sheets (Calc / Settings hold no data)
        "sheets": [ALL_RUNS, LATEST_RUN] + [n for n, _ in kf.runs] if len(kf.runs) > 1 else [],
        "sheet": sheet if sheet else ALL_RUNS,
    })
    return df
