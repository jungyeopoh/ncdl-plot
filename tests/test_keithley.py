"""B-016: Keithley 4200A-SCS Excel exports load with no column editing."""
import glob
from pathlib import Path

import pytest

from ncdlplot.pipeline import render
from ncdlplot.io import keithley
from ncdlplot.core.auto import assign_roles
from ncdlplot.io.columns import analyze
from ncdlplot.pipeline import auto_spec
from ncdlplot.io.loaders import read_table

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "samples" / "synthetic"
PRIVATE = ROOT / "samples" / "private" / "RawData"


def test_transfer_runs_and_fet_symbols():
    p = SYN / "keithley_transfer_like.xls"
    assert keithley.is_keithley(p)
    kf = keithley.read_keithley(p)
    assert [n for n, _ in kf.runs] == ["Data", "Append1"] and kf.run_kind == "Run"
    assert kf.default_x == "GateV" and kf.default_y == ["DrainI", "GateI"]   # F-017: gate leakage drawn too
    spec = auto_spec(p)
    assert spec.series[0].x == "GateV" and [s.y for s in spec.series] == ["DrainI", "GateI"] * 2
    assert [s.label for s in spec.series] == ["I_{D}, Run 1", "I_{G}, Run 1", "I_{D}, Run 2", "I_{G}, Run 2"]
    ig = spec.series[1]
    assert ig.line_style == "dash" and ig.marker == "none" and ig.color == spec.series[0].color and ig.abs_y
    assert (spec.x.title, spec.y.title, spec.y.scale) == ("V_{G} (V)", "I_{D}, I_{G} (A)", "log")
    render(spec, ROOT)


def test_one_run_by_sheet():
    df = read_table(SYN / "keithley_transfer_like.xls", "Append1")
    assert "Run" not in df.columns and len(df) == 162
    assert df.attrs["runs"] == ["Data", "Append1"]


def test_current_sweep_x_is_forced_current():
    p = SYN / "keithley_currsweep_like.xlsx"
    df = read_table(p)
    cols = {c.name: c for c in assign_roles(analyze(df))}
    assert cols["AI"].role == "x" and cols["AV"].role == "y" and cols["Cycle"].role == "group"
    assert cols["G"].role == "unused" and cols["G"].quantity == "conductance"   # formula: available, not default
    spec = auto_spec(p)
    assert (spec.x.title, spec.y.title) == ("I (µA)", "V (mV)")
    assert [s.label for s in spec.series] == ["Cycle 1", "Cycle 2", "Cycle 3"]


def test_pmu_spot_means_get_pulse_number_and_sensing_current():
    p = SYN / "keithley_pulse_read_like.xls"
    spec = auto_spec(p)
    assert spec.series[0].x == "Pulse" and spec.x.title == "Pulse Number"
    left = [s.y for s in spec.series if s.axis == "left"]
    right = [s.y for s in spec.series if s.axis == "right"]
    assert left == ["BSMIHI"] and right == ["ASMVHI"]                  # sensing channel I, driving channel V
    assert spec.y.title.startswith("I_{B}") and spec.y2.title.startswith("V_{A}")
    render(spec, ROOT)


def test_right_axis_follows_groups_and_has_its_own_colour():
    # two runs + right axis: one right series per run (no line from run 1 into run 2), colour not a run colour
    import pandas as pd
    from ncdlplot.io import loaders
    p = SYN / "keithley_pulse_read_like.xls"
    kf = keithley.read_keithley(p)
    kf.runs = kf.runs + [("Append1", kf.runs[0][1])]
    key = (str(p.resolve()), p.stat().st_mtime_ns)
    loaders._KEITHLEY_CACHE.clear()
    loaders._KEITHLEY_CACHE[key] = kf
    try:
        spec = auto_spec(p)
    finally:
        loaders._KEITHLEY_CACHE.clear()
    right = [s for s in spec.series if s.axis == "right"]
    left = [s for s in spec.series if s.axis == "left"]
    assert len(right) == 2 and all(s.where for s in right)
    assert right[0].color not in {s.color for s in left}
    assert isinstance(read_table(p), pd.DataFrame)


def test_plain_excel_is_not_keithley(tmp_path):
    import pandas as pd
    p = tmp_path / "plain.xlsx"
    pd.DataFrame({"V (V)": [0, 1, 2], "I (A)": [0, 1e-6, 2e-6]}).to_excel(p, index=False)
    assert not keithley.is_keithley(p)
    assert list(read_table(p).columns) == ["V (V)", "I (A)"]


@pytest.mark.skipif(not PRIVATE.exists(), reason="PI files are only on the work PC (samples/private)")
def test_all_private_keithley_files_load():
    files = sorted(glob.glob(str(PRIVATE / "**" / "*.xls"), recursive=True))
    assert files
    for f in files:
        spec = auto_spec(f)
        df = read_table(f)
        meta = df.attrs["column_meta"]
        assert spec.series, f
        assert spec.series[0].x in meta, f                     # X chosen from the test setup, not guessed
        assert all(s.y in meta for s in spec.series), f


def test_latest_run_choice():
    df = read_table(SYN / "keithley_transfer_like.xls", "Latest run")
    assert "Run" not in df.columns and df.attrs["sheet"] == "Latest run"
    assert df.attrs["sheets"][:2] == ["All runs", "Latest run"]
    full = read_table(SYN / "keithley_transfer_like.xls", "All runs")
    assert "Run" in full.columns


def test_settings_lines_for_file_info():
    lines = read_table(SYN / "keithley_transfer_like.xls").attrs["info"]
    assert lines[0].startswith("Test Tranfer#1@1") and lines[1] == "2 run(s): Data, Append1"
    assert any(x.startswith("Gate (SMU2, GateV): Voltage Sweep") for x in lines)
    pmu = read_table(SYN / "keithley_pulse_read_like.xls").attrs["info"]
    assert any("amplitude 0.1 V" in x for x in pmu)
