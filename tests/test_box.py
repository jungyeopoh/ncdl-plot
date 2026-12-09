"""O-002: box charts (one box per X value, or one per column with the values beside it)."""
from pathlib import Path

from matplotlib.patches import PathPatch

from ncdlplot.core.spec import Axis, DataSource, FigureSpec, Series
from ncdlplot.pipeline import render

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def _boxes(ax):
    return [p for p in ax.patches if isinstance(p, PathPatch) and p.get_gid() == "ncdl-bar"]


def test_one_box_per_device_for_each_state():
    d = {"d": DataSource(path=str(SYN / "device_lrs_hrs.csv"))}
    ser = [Series(data="d", x="Device Number", y=y, kind="box", color=c, marker_fill="filled", label=lab)
           for y, c, lab in (("LRS (uS)", "#D04040", "LRS"), ("HRS (uS)", "#4060D0", "HRS"))]
    res = render(FigureSpec(name="box", data=d, series=ser, x=Axis(title="Device Number"), y=Axis(title="G (µS)")))
    assert len(_boxes(res.ax)) == 40
    lo, hi = res.limits["y"]
    assert lo <= 700 and hi >= 3100


def test_box_per_column_with_points_names_the_columns():
    d = {"d": DataSource(path=str(SYN / "layer_current.csv"), formulas={"Row number": "row"})}
    cols = ["1st Layer (nA)", "2nd Layer (nA)", "3rd Layer (nA)", "4th Layer (nA)"]
    ser = [Series(data="d", x="Row number", y=c, label=c.split(" (")[0], kind="box", box_group="series",
                  box_points=True, color="#E06666", marker_fill="filled") for c in cols]
    res = render(FigureSpec(name="layers", data=d, series=ser, x=Axis(title=""), y=Axis(title="I (nA)"), legends=[]))
    assert len(_boxes(res.ax)) == 4
    assert [t.get_text() for t in res.ax.get_xticklabels()] == ["1st Layer", "2nd Layer", "3rd Layer", "4th Layer"]
    pts = [ln for ln in res.ax.get_lines() if ln.get_linestyle() == "None" and len(ln.get_xdata()) == 80]
    assert len(pts) == 4
    x0, x1 = res.ax.get_xlim()
    assert all(x0 < min(ln.get_xdata()) and max(ln.get_xdata()) < x1 for ln in pts)   # points stay in the frame


def test_window_box_per_column_without_x(tmp_path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from ncdlplot.gui.session import Session
    s = Session()
    s.load(SYN / "layer_current.csv")
    s.set_role("1st Layer (nA)", "y")                     # every column is a group of values, no X (F-032: default)
    s.build()
    for ser in s.spec.series:
        s.set_series(ser.y, kind="box", box_group="series", box_points=True)
    spec = s.build()
    assert spec.x.title == "" and spec.legends == [] and all(x.x == "Read number" for x in spec.series)
    s.render()
