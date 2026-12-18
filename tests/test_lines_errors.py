"""O-007/008/009: spline and step lines, symbol outline colour, x errors, error band, cap length."""

import numpy as np
import pandas as pd

from ncdlplot.core.spec import Axis, DataSource, FigureSpec, Series
from ncdlplot.pipeline import render


def _spec(tmp_path, **series):
    x = np.arange(1.0, 9.0)
    y = np.array([1.0, 3.0, 2.0, 5.0, 4.0, 7.0, 6.0, 8.0])
    p = tmp_path / "d.csv"
    pd.DataFrame({"x": x, "y": y, "ey": 0.3 + 0 * x, "ex": 0.2 + 0 * x}).to_csv(p, index=False)
    s = Series(data="d", x="x", y="y", **series)
    return FigureSpec(name="t", data={"d": DataSource(path=str(p))}, series=[s], x=Axis(title="x"), y=Axis(title="y"))


def test_spline_passes_through_every_point_and_is_smooth(tmp_path):
    res = render(_spec(tmp_path, kind="line+symbol", connect="spline"))
    lines = [ln for ln in res.ax.get_lines() if ln.get_linestyle() != "None"]
    lx, ly = lines[0].get_data()
    assert len(lx) > 60                                        # dense, smooth line
    for xi, yi in zip(range(1, 9), [1, 3, 2, 5, 4, 7, 6, 8]):
        assert np.min(np.hypot(lx - xi, ly - yi)) < 1e-9       # through the measured points
    sym = [ln for ln in res.ax.get_lines() if ln.get_linestyle() == "None"]
    assert len(sym[0].get_xdata()) == 8                        # symbols only on the points


def test_spline_on_a_log_axis_stays_positive(tmp_path):
    spec = _spec(tmp_path, kind="line", connect="spline")
    spec.y = Axis(title="y", scale="log")
    ly = res_y = render(spec).ax.get_lines()[0].get_ydata()
    assert np.all(np.asarray(res_y) > 0) and len(ly) > 60


def test_step_line_and_symbol_outline_colour(tmp_path):
    res = render(_spec(tmp_path, kind="line+symbol", connect="step", marker_fill="filled", color="#FF0000",
                       marker_edge_color="#000000"))
    lines = res.ax.get_lines()
    assert any(ln.get_drawstyle() == "steps-post" for ln in lines)
    sym = [ln for ln in lines if ln.get_linestyle() == "None"][0]
    assert sym.get_markeredgecolor() == "#000000" and sym.get_markerfacecolor() == "#FF0000"


def test_x_and_y_error_bars_cap_length_and_band(tmp_path):
    res = render(_spec(tmp_path, kind="scatter", yerr="ey", xerr="ex", error_cap=0))
    caps = [c for c in res.ax.containers if c.__class__.__name__ == "ErrorbarContainer"]
    assert caps and caps[0].has_xerr and caps[0].has_yerr and not caps[0].lines[1]
    band = render(_spec(tmp_path, kind="line", yerr="ey", error_style="band"))
    assert any(c.__class__.__name__ in ("PolyCollection", "FillBetweenPolyCollection") for c in band.ax.collections)


def test_histogram_on_a_log_axis_uses_equal_log_width_bins(tmp_path):
    rng = np.random.default_rng(3)
    g = np.concatenate([10 ** rng.normal(-6, 0.3, 300), 10 ** rng.normal(-4, 0.25, 300)])
    p = tmp_path / "g.csv"
    pd.DataFrame({"G (S)": g}).to_csv(p, index=False)
    s = Series(data="d", x="G (S)", y="G (S)", kind="bar", stat="hist", marker_fill="filled")
    res = render(FigureSpec(name="h", data={"d": DataSource(path=str(p))}, series=[s],
                            x=Axis(title="G (S)", scale="log"), y=Axis(title="Count")))
    w = np.array([b.get_width() for b in res.ax.patches if b.get_gid() == "ncdl-bar"])
    assert np.allclose(w[1:] / w[:-1], w[1] / w[0])           # O-010: log-spaced bins


def test_asymmetric_y_errors_plus_and_minus_columns(tmp_path):
    """O-029: yerr = + error, yerr_minus = - error (Origin Plus / Minus columns), bars and band."""
    spec = _spec(tmp_path, kind="scatter", yerr="ey", yerr_minus="ex", error_cap=0)
    res = render(spec)
    eb = [c for c in res.ax.containers if c.__class__.__name__ == "ErrorbarContainer"][0]
    segs = eb.lines[2][0].get_segments()
    lo = np.array([s[0][1] for s in segs])
    hi = np.array([s[1][1] for s in segs])
    y = np.array([1.0, 3.0, 2.0, 5.0, 4.0, 7.0, 6.0, 8.0])
    assert np.allclose(y - lo, 0.2) and np.allclose(hi - y, 0.3)
    band = render(_spec(tmp_path, kind="line", yerr="ey", yerr_minus="ex", error_style="band"))
    poly = [c for c in band.ax.collections if c.__class__.__name__ in ("PolyCollection", "FillBetweenPolyCollection")]
    v = poly[0].get_paths()[0].vertices
    assert np.isclose(v[:, 1].min(), 1.0 - 0.2) and np.isclose(v[:, 1].max(), 8.0 + 0.3)


def test_minus_column_without_plus_column_draws_nothing(tmp_path):
    res = render(_spec(tmp_path, kind="scatter", yerr_minus="ex"))
    assert not [c for c in res.ax.containers if c.__class__.__name__ == "ErrorbarContainer"]
