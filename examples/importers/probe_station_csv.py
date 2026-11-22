"""Example importer: copy this file into ~/.ncdlplot/importers/ and change it for your own file type.

It reads a made-up probe-station CSV whose first line is "# NCDL probe station" and whose columns are
"Vgs[V]", "Ids[A]", "Igs[A]", and says what each column is with words from ncdlplot/formats/vocabulary.py.
Any Python is fine here (pandas and numpy are available in the Windows program too); the only rule is what
read() returns: a pandas DataFrame (+ optional df.attrs["column_meta"]) or a formats.dataset.DataSet.
"""
from pathlib import Path

import pandas as pd

NAME = "NCDL probe station CSV (example)"


def matches(path) -> bool:
    p = Path(path)
    if p.suffix.lower() != ".csv":
        return False
    with open(p, encoding="utf-8", errors="ignore") as f:
        return f.readline().strip().lower() == "# ncdl probe station"


def read(path, sheet=None) -> pd.DataFrame:
    df = pd.read_csv(path, comment="#")
    df = df.rename(columns={"Vgs[V]": "VGS (V)", "Ids[A]": "IDS (A)", "Igs[A]": "IGS (A)"})
    df.attrs["column_meta"] = {
        "VGS (V)": {"quantity": "voltage", "unit": "V", "symbol": "V_{GS}", "terminal": "gate"},
        "IDS (A)": {"quantity": "current", "unit": "A", "symbol": "I_{D}", "terminal": "drain"},
        "IGS (A)": {"quantity": "current", "unit": "A", "symbol": "I_{G}", "terminal": "gate", "secondary": True},
    }
    df.attrs["default_x"] = "VGS (V)"
    df.attrs["default_y"] = ["IDS (A)", "IGS (A)"]
    df.attrs["info"] = {"instrument": "probe station (example)"}
    return df
