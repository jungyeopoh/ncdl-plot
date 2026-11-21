"""Formula columns (F-013): computed from other columns, stored in the spec, reproducible."""
from pathlib import Path

import numpy as np
import pytest

from ncdlplot.core.renderer import render
from ncdlplot.core.spec import FigureSpec
from ncdlplot.gui.session import Session
from ncdlplot.io.formulas import apply_formulas, evaluate, parse_lines
from ncdlplot.io.loaders import read_table

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "samples" / "synthetic"


def test_names_units_and_functions():
    df = read_table(SYN / "output_long.csv")
    out = apply_formulas(df, {"Id_uA": "Id*1e6", "R": "Vd/Id", "absId": "abs(col('Id (A)'))"})
    assert np.allclose(out["Id_uA"], df["Id (A)"] * 1e6)
    t = read_table(SYN / "transfer_keithley_like.csv")
    gm = evaluate(t, "grad(DrainI, GateV)")
    assert gm.shape == (len(t),)


def test_bad_formulas_explain_themselves():
    df = read_table(SYN / "ltp_ltd.csv")
    with pytest.raises(ValueError, match="Columns you can use"):
        evaluate(df, "Gx * 2")
    with pytest.raises(ValueError):
        evaluate(df, "__import__('os')")
    assert parse_lines("a = Conductance*2\n# note\n\nb = a+1") == {"a": "Conductance*2", "b": "a+1"}


def test_formula_column_plots_and_round_trips(tmp_path):
    s = Session()
    s.load(SYN / "transfer_keithley_like.csv")
    s.set_formulas({"gm": "abs(grad(DrainI, GateV))"})
    s.set_role("gm", "y")
    s.set_role("DrainI", "none")
    s.set_role("GateI", "none")
    res = s.render()
    assert s.spec.series[0].y == "gm"
    p = tmp_path / "fig.json"
    s.spec.dump(p)
    again = render(FigureSpec.load(p), ".")       # re-computed from the raw file
    assert again.limits["y"] == res.limits["y"]
