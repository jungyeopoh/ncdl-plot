"""Column detection: the right X/Y, scales and titles for typical device files."""
from pathlib import Path

import pytest

from ncdlplot.pipeline import render
from ncdlplot.common.labels import param_label
from ncdlplot.core.auto import assign_roles
from ncdlplot.io.columns import analyze
from ncdlplot.pipeline import auto_spec
from ncdlplot.io.loaders import read_table

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "samples" / "synthetic"
R7A = ROOT / "examples" / "R7a" / "data"

CASES = [
    # file, x column, y columns, y scale, x title, y title
    (SYN / "transfer_keithley_like.csv", "GateV", ["DrainI", "GateI"], "log", "V_{G} (V)", "I_{D}, I_{G} (A)"),
    (SYN / "b1500_like.csv", "Vg", ["Id"], "log", "V_{G} (V)", "I_{D} (A)"),
    (SYN / "output_long.csv", "Vd (V)", ["Id (A)"], "linear", "V_{D} (V)", "I_{D} (µA)"),
    (SYN / "memristor_iv.txt", "Voltage(V)", ["Current(A)"], "log", "Voltage (V)", "Current (A)"),
    (SYN / "pulse_response.csv", "Time (s)", ["Current (A)"], "linear", "Time (s)", "Current (nA)"),
    (SYN / "ltp_ltd.csv", "Pulse Number", ["Conductance (uS)"], "linear", "Pulse Number", "Conductance (µS)"),
    (SYN / "retention.csv", "Time (s)", ["LRS (Ohm)", "HRS (Ohm)"], "log", "Time (s)", "LRS, HRS (\u03a9)"),
    (SYN / "raman.csv", "Raman shift (cm-1)", ["Intensity (a.u.)"], "linear", "Raman Shift (cm^{-1})",
     "Intensity (a.u.)"),
    (R7A / "R7a_c_IV_measured.csv", "VDS_V", None, "linear", "V_{DS} (V)", "I_{meas} (µA)"),
    (R7A / "R7a_f_freq_experiment.csv", "Vin_V", ["Exp_kHz", "Model_kHz"], "linear", "V_{IN} (V)", None),
]


@pytest.mark.parametrize("path,x,ys,yscale,xt,yt", CASES, ids=[c[0].stem for c in CASES])
def test_auto_spec(path, x, ys, yscale, xt, yt):
    spec = auto_spec(path)
    assert spec.series[0].x == x
    if ys:
        assert sorted({s.y for s in spec.series if s.axis == 'left'}) == sorted(ys)
    assert spec.y.scale == yscale
    assert spec.x.title == xt
    if yt:
        assert spec.y.title == yt
    res = render(spec, ROOT)
    assert not [w for w in res.warnings if "Arial" not in w]


def test_long_format_groups():
    spec = auto_spec(SYN / "output_long.csv")
    assert len(spec.series) == 5
    assert spec.series[0].label == "V_{G} = 0 V"
    assert spec.series[0].color != spec.series[-1].color   # ordered gradient


def test_retention_log_time():
    spec = auto_spec(SYN / "retention.csv")
    assert spec.x.scale == "log"


def test_user_override_x_and_quantity():
    """The column panel: user says X is current -> the spec follows."""
    spec = auto_spec(SYN / "memristor_iv.txt", x="Current(A)", y=["Voltage(V)"])
    assert spec.series[0].x == "Current(A)" and spec.series[0].y == "Voltage(V)"
    spec = auto_spec(SYN / "ltp_ltd.csv", quantities={"Conductance (uS)": "current"})
    assert spec.y.title.startswith("Conductance")


def test_param_label():
    assert param_label("Imeas_VGS-1.5") == "V_{GS} = -1.5 V"
    assert param_label("dVeff_I10uA") == "I = 10 µA"


def test_constant_and_flag_columns_ignored():
    cols = assign_roles(analyze(read_table(SYN / "transfer_keithley_like.csv")))
    roles = {c.name: c.role for c in cols}
    assert roles["DrainV"] == "constant"
    cols = assign_roles(analyze(read_table(R7A / "R7a_c_IV_model.csv")))
    assert {c.name: c.role for c in cols}["VDS_extrapolated"] == "flag"


def _arrows(res):
    return [t for t in res.ax.texts if t.arrow_patch is not None] if res else []


def test_sweep_arrows_on_round_trips():
    from ncdlplot.core.renderer import sweep_branches
    import numpy as np
    assert len(sweep_branches(np.array([0, 1, 2, 3, 2, 1, 0, -1, -2, -3, -2, -1, 0.0]))) == 4
    def with_arrows(spec):  # F-006: arrows are opt-in now
        spec.series = [s.model_copy(update={"arrows": "auto"}) if i == 0 or s.y == spec.series[0].y else s
                       for i, s in enumerate(spec.series)]
        return spec
    assert all(s.arrows == "none" for s in auto_spec(SYN / "memristor_iv.txt").series)
    t = render(with_arrows(auto_spec(SYN / "transfer_keithley_like.csv")), ROOT)
    assert len([a for a in t.ax.texts if getattr(a, "arrow_patch", None) is not None]) == 2   # I_D only
    m = render(with_arrows(auto_spec(SYN / "memristor_iv.txt")), ROOT)
    assert len([a for a in m.ax.texts if getattr(a, "arrow_patch", None) is not None]) == 4
    o = render(with_arrows(auto_spec(SYN / "output_long.csv")), ROOT)
    assert not [a for a in o.ax.texts if getattr(a, "arrow_patch", None) is not None]


def test_right_axis_for_second_quantity(tmp_path):
    """B-005: pulse voltage goes to the right axis next to the current."""
    spec = auto_spec(SYN / "pulse_response.csv")
    right = [s for s in spec.series if s.axis == "right"]
    assert [s.y for s in right] == ["Voltage (V)"]
    assert spec.y2 is not None and spec.y2.title == "Voltage (V)"
    res = render(spec, ROOT)
    assert res.ax2 is not None and "y2" in res.limits
    assert res.ax2.get_position().bounds == res.ax.get_position().bounds   # same frame
    from ncdlplot.export.save import save
    from ncdlplot.core import checks
    save(res, tmp_path, formats=["svg"], write_spec=False)
    assert checks.check_svg(tmp_path / f"{spec.name}.svg", spec.size.base_pt) == []
    fw, fh = checks.svg_frame_mm(tmp_path / f"{spec.name}.svg")
    assert abs(fw - spec.size.frame_mm[0]) < 0.1 and abs(fh - spec.size.frame_mm[1]) < 0.1


def test_workbook_picks_data_sheet():
    """Generic workbook: Settings sheet first, data in Run1."""
    df = read_table(SYN / "multisheet_like.xlsx")
    assert df.attrs["sheet"] == "Run1" and df.attrs["sheets"] == ["Settings", "Run1"]
    spec = auto_spec(SYN / "multisheet_like.xlsx")
    assert spec.series[0].x == "DrainV" and len(spec.series) == 3     # one curve per GateV step
    assert spec.x.title == "V_{D} (V)" and spec.series[0].label == "V_{G} = 1 V"


# ---------------------------------------------------------------- B-012 categories and bars
def test_category_csv_gives_bars():
    df = read_table(SYN / "accuracy_compare.csv")
    assert df["Method"].tolist()[:2] == ["Software", "Ideal device"]
    spec = auto_spec(SYN / "accuracy_compare.csv")
    assert [s.kind for s in spec.series] == ["bar"] and spec.series[0].x == "Method"
    assert spec.y.title == "Accuracy (%)" and spec.legends == []
    res = render(spec)
    assert [t.replace("\n", " ") for _, t in res.tick_labels["x"]] == \
        ["Software", "Ideal device", "This work", "Linear model"]
    assert res.limits["y"][0] == 0                      # bars start at zero
    assert not res.overlaps


def test_grouped_bars_side_by_side():
    spec = auto_spec(SYN / "dataset_accuracy.csv")
    assert [s.kind for s in spec.series] == ["bar", "bar"] and len(spec.legends) == 1
    res = render(spec)
    rects = [p for p in res.ax.patches if p is not res.ax.patch]
    assert len(rects) == 6
    first = sorted((r.get_x(), r.get_x() + r.get_width()) for r in rects)[:2]
    assert first[0][1] <= first[1][0] + 1e-9            # neighbours do not overlap


def test_excel_label_column(tmp_path):
    import pandas as pd
    p = tmp_path / "acc.xlsx"
    pd.DataFrame({"Sample": ["A", "B", "C"], "Ion/Ioff": [1e5, 3e6, 2e4]}).to_excel(p, index=False)
    df = read_table(p)
    assert df["Sample"].tolist() == ["A", "B", "C"] and df["Ion/Ioff"].iloc[1] == 3e6
    assert auto_spec(p).series[0].kind == "bar"


def test_numeric_tables_unchanged_by_label_rule():
    # key/value preamble lines must not be taken for a category table
    df = read_table(SYN / "b1500_like.csv")
    assert all(pd_is_numeric(df[c]) for c in df.columns)


def pd_is_numeric(s):
    import pandas as pd
    return pd.api.types.is_numeric_dtype(s)


def test_instrument_names_confident():
    cols = {c.name: c for c in analyze(read_table(SYN / "transfer_keithley_like.csv"))}
    assert all(cols[n].confidence >= 0.9 for n in ("GateV", "DrainI", "GateI"))
    assert cols["GateV"].quantity == "voltage" and cols["DrainI"].quantity == "current"


# ---------------------------------------------------------------- B-035 error bars
def test_error_columns_become_error_bars():
    spec = auto_spec(SYN / "epoch_accuracy.csv")
    assert [(s.y, s.yerr) for s in spec.series] == [("Accuracy (%)", "Std (%)")]
    res = render(spec)
    assert len(res.ax.collections) >= 1 and not res.overlaps
    spec = auto_spec(SYN / "dataset_accuracy_err.csv")
    assert [s.yerr for s in spec.series] == ["Software std (%)", "This work std (%)"]
    assert all(s.kind == "bar" for s in spec.series)
    assert read_table(SYN / "dataset_accuracy_err.csv")["Dataset"].tolist()[0] == "MNIST"
    assert not render(spec).overlaps


# ---------------------------------------------------------------- B-036 Origin-style header rows
def test_origin_name_unit_comment_rows(tmp_path):
    import pandas as pd
    a = tmp_path / "units_row.csv"
    a.write_text("Vg,Id\nV,A\n-2,1e-12\n-1,1e-10\n0,1e-8\n1,1e-6\n2,1e-5\n", encoding="utf-8")
    assert list(read_table(a).columns) == ["Vg (V)", "Id (A)"]
    assert auto_spec(a).y.scale == "log"
    b = tmp_path / "comments_row.csv"
    b.write_text("Gate voltage,Drain current\nV,µA\ndevice A,after anneal\n-2,0.1\n-1,0.5\n0,2\n1,8\n",
                 encoding="utf-8")
    assert list(read_table(b).columns) == ["Gate voltage (V)", "Drain current (µA)"]
    c = tmp_path / "units.xlsx"
    pd.DataFrame([["Time", "Current"], ["s", "nA"], ["", ""], [0, 1], [1, 2], [2, 3]]).to_excel(
        c, index=False, header=False)
    assert list(read_table(c).columns) == ["Time (s)", "Current (nA)"]


# ---------------------------------------------------------------- B-037 encodings, Korean headers
@pytest.mark.parametrize("enc", ["utf-16", "cp949", "utf-8"])
def test_korean_headers_any_encoding(tmp_path, enc):
    p = tmp_path / f"k_{enc}.txt"
    p.write_text("게이트 전압 (V)\t드레인 전류 (A)\n" +
                 "".join(f"{v / 10:g}\t{1e-9 * 10 ** (v / 10):g}\n" for v in range(-20, 21)), encoding=enc)
    spec = auto_spec(p)
    assert (spec.x.title, spec.y.title, spec.y.scale) == ("V_{G} (V)", "I_{D} (A)", "log")


# ---------------------------------------------------------------- B-038 side-by-side data sets
def test_side_by_side_xy_pairs(tmp_path):
    import numpy as np
    import pandas as pd
    v1, v2 = np.linspace(-2, 2, 41), np.linspace(-3, 3, 31)
    df = pd.DataFrame({"Vg (V)": pd.Series(v1), "Id (A)": pd.Series(1e-9 * 10 ** v1), "": pd.Series(dtype=float),
                       "Vg (V) ": pd.Series(v2), "Id (A) ": pd.Series(1e-10 * 10 ** (v2 / 1.5))})
    p = tmp_path / "pairs.xlsx"
    df.to_excel(p, index=False)
    spec = auto_spec(p)
    assert [(s.x.strip(), s.y.strip()) for s in spec.series] == [("Vg (V)", "Id (A)")] * 2
    assert spec.series[0].x != spec.series[1].x and spec.y2 is None
    assert [s.label for s in spec.series] == ["I_{D} #1", "I_{D} #2"]
    res = render(spec)
    assert res.limits["x"] == (-3.0, 3.0) and not res.overlaps


# ---------------------------------------------------------------- B-039 clock times
def test_clock_time_columns(tmp_path):
    import datetime as dt
    import pandas as pd
    p = tmp_path / "clock.csv"
    p.write_text("Timestamp,Resistance (Ohm)\n" + "".join(
        f"2026-11-22 10:{m:02d}:{s:02d},{1000 + m}\n" for m in range(30) for s in (0, 30)), encoding="utf-8")
    df = read_table(p)
    assert list(df.columns) == ["Timestamp (s)", "Resistance (Ohm)"] and df.iloc[2, 0] == 60.0
    assert auto_spec(p).x.title.startswith("Timestamp")
    q = tmp_path / "clock.xlsx"
    t0 = dt.datetime(2026, 11, 22, 10, 0, 0)
    pd.DataFrame({"Time": [t0 + dt.timedelta(seconds=30 * i) for i in range(10)],
                  "R (Ohm)": [1000 + i for i in range(10)]}).to_excel(q, index=False)
    df = read_table(q)
    assert list(df.columns) == ["Time (s)", "R (Ohm)"] and df.iloc[3, 0] == 90.0


# ---------------------------------------------------------------- B-042 device names in long format
def test_device_names_become_series(tmp_path):
    import numpy as np
    p = tmp_path / "long_dev.csv"
    rows = ["Device,Vg (V),Id (A)"]
    for dev, sh in (("A1", 0.0), ("A2", 0.5), ("B1", -0.4)):
        rows += [f"{dev},{v:g},{1e-12 + 1e-9 * 10 ** (v + sh):.4g}" for v in np.linspace(-2, 2, 21)]
    p.write_text("\n".join(rows) + "\n", encoding="utf-8")
    spec = auto_spec(p)
    assert [s.label for s in spec.series] == ["A1", "A2", "B1"] and spec.series[0].kind != "bar"
    assert spec.x.title == "V_{G} (V)" and spec.y.scale == "log"
    res = render(spec)
    assert len(res.ax.get_lines()) >= 3 and not res.overlaps


def test_device_names_in_gui(app=None):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from ncdlplot.gui.session import Session, series_key
    s = Session()
    s.load(str(SYN / "accuracy_compare.csv"))          # unique names stay a category axis (bars)
    assert s.build().series[0].kind == "bar"
    assert series_key(s.spec.series[0]) == "Accuracy (%)"


def test_device_ids_are_not_dates(tmp_path):
    p = tmp_path / "ids.csv"
    p.write_text("Device,Ion/Ioff\n1-1,1e5\n1-2,3e5\n2-1,2e6\n2-2,8e5\n", encoding="utf-8")
    df = read_table(p)
    assert df["Device"].tolist() == ["1-1", "1-2", "2-1", "2-2"]
    assert auto_spec(p).series[0].kind == "bar"


def test_side_by_side_pairs_csv_duplicate_names(tmp_path):
    import numpy as np
    p = tmp_path / "pairs.csv"
    v1, v2 = np.linspace(-2, 2, 41), np.linspace(-3, 3, 41)
    p.write_text("Vg (V),Id (A),Vg (V),Id (A)\n" + "".join(
        f"{a:g},{1e-9 * 10 ** a:.4g},{b:g},{1e-10 * 10 ** (b / 1.5):.4g}\n" for a, b in zip(v1, v2)), encoding="utf-8")
    spec = auto_spec(p)
    assert [(s.x, s.y) for s in spec.series] == [("Vg (V)", "Id (A)"), ("Vg (V).1", "Id (A).1")]
    assert spec.y2 is None
