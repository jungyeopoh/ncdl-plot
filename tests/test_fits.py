"""B-014: fits recover known parameters, render as dashed lines, show up in the GUI."""
from pathlib import Path

import numpy as np
import pytest

from ncdlplot.core.fits import fit, format_params
from ncdlplot.pipeline import render
from ncdlplot.pipeline import auto_spec

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


@pytest.mark.parametrize("model,f,truth", [
    ("linear", lambda x: 3 + 2 * x, {"a": 3, "b": 2}),
    ("exp", lambda x: 5 + 20 * np.exp(-x / 7), {"y0": 5, "A": 20, "tau": 7}),
    ("saturation", lambda x: 2 + 10 * (1 - np.exp(-x / 12)), {"y0": 2, "A": 10, "tau": 12}),
    ("power", lambda x: 4 * x ** 0.5, {"A": 4, "b": 0.5}),
])
def test_single_models_exact(model, f, truth):
    x = np.linspace(0.5, 50, 60)
    r = fit(x, f(x), model)
    for k, v in truth.items():
        assert r.params[k] == pytest.approx(v, rel=1e-4), (k, r.params)
    assert r.r2 > 0.999999


def test_double_exp_ppf_with_noise():
    rng = np.random.default_rng(1)
    t = np.geomspace(10, 2000, 25)
    y = 100 + 80 * np.exp(-t / 30) + 40 * np.exp(-t / 400) + rng.normal(0, 0.5, t.size)
    r = fit(t, y, "double_exp")
    assert r.params["tau1"] == pytest.approx(30, rel=0.05) and r.params["tau2"] == pytest.approx(400, rel=0.05)
    assert r.params["tau1"] < r.params["tau2"] and r.r2 > 0.999
    assert fit(t, y, "double_exp").params == r.params            # deterministic


def test_fit_range_and_errors():
    x = np.linspace(0, 10, 50)
    y = np.where(x < 5, 2 * x, 100.0)
    r = fit(x, y, "linear", x_range=(0, 4.9))
    assert r.params["b"] == pytest.approx(2) and r.xfit.min() == 0 and r.xfit.max() == pytest.approx(4.9)
    with pytest.raises(ValueError):
        fit(x[:3], y[:3], "double_exp")
    with pytest.raises(ValueError):
        fit(x, y, "lorentz")


def test_format_params_units():
    r = fit(np.linspace(0, 50, 30), 5 + 20 * np.exp(-np.linspace(0, 50, 30) / 7), "exp")
    assert format_params(r, "ms")[-1] == "τ = 7 ms"


def test_render_fit_line_and_box():
    spec = auto_spec(SYN / "ppf.csv")
    spec.series[0] = spec.series[0].model_copy(update={"kind": "scatter", "fit": "double_exp", "fit_text": True})
    res = render(spec)
    assert len(res.fits) == 1 and res.fits[0]["r2"] > 0.99
    curve = [ln for ln in res.ax.get_lines() if len(ln.get_xdata()) == 300]
    assert curve and curve[0].get_linestyle() not in ("-", "None"), "dashed fit curve missing"
    texts = [t.get_text() for lg in res.ax.artists for t in lg.get_texts()] if res.ax.artists else []
    assert any("tau" in t or "τ" in t for t in texts)
    assert not res.overlaps, res.overlaps


def test_bad_fit_is_a_warning_not_a_crash():
    spec = auto_spec(SYN / "ppf.csv")
    spec.series[0] = spec.series[0].model_copy(update={"fit": "double_exp", "fit_range": (0.0, 0.025)})
    res = render(spec)
    assert not res.fits and any("fit of" in w for w in res.warnings)


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_gui_fit_column_and_preset(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "ppf.csv"))
    box = w.plots.cellWidget(0, 9)
    box.setCurrentIndex(box.findData("exp"))
    w.refresh(structure=True)
    s = w.session.spec.series[0]
    assert s.fit == "exp" and s.kind == "scatter" and len(w.session.result.fits) == 1
    assert any(w.messages.item(i).text().startswith("ƒ") for i in range(w.messages.count()))
    from ncdlplot.core import preset as presets
    pp = next(p for p, _, _ in presets.available() if p.name == "PPF (double-exp fit)")
    w.session.apply_preset(pp)
    w.session.render()
    assert w.session.spec.series[0].fit == "double_exp"
    w.close()


# ---------------------------------------------------------------- B-015 distributions
def test_cdf_and_histogram_session():
    from ncdlplot.gui.session import Session, series_key
    s = Session()
    s.load(str(SYN / "switching_variation.csv"))
    s.build()
    for se in s.spec.series:
        s.set_series(series_key(se), kind="line+symbol", stat="cdf")
    res = s.render()
    assert s.spec.y.title == "Cumulative probability (%)" and res.limits["y"] == (0, 100)
    assert s.spec.x.title == "V_{SET}, V_{RESET} (V)"
    ln = res.ax.get_lines()[0]
    yd = ln.get_ydata()
    assert np.all(np.diff(ln.get_xdata()) >= 0) and yd[0] == pytest.approx(0.5) and yd[-1] == pytest.approx(99.5)
    for se in s.spec.series:
        s.set_series(series_key(se), kind="bar", stat="hist", bins=10)
    res = s.render()
    bars = [p for p in res.ax.patches if p.get_gid() == "ncdl-bar"]
    assert len(bars) == 20 and sum(b.get_height() for b in bars) == 200
    assert s.spec.y.title == "Count" and not res.overlaps


def test_gui_type_cdf(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "switching_variation.csv"))
    box = w.plots.cellWidget(0, 2)
    box.setCurrentIndex(box.findData("cdf"))
    assert w.session.spec.series[0].stat == "cdf" and w.plots.cellWidget(0, 2).currentData() == "cdf"
    w.close()


# ---------------------------------------------------------------- B-019 heatmap
def test_confusion_matrix_heatmap():
    from ncdlplot.io.loaders import read_table
    df = read_table(SYN / "confusion_matrix.csv")
    assert list(df.columns[:3]) == ["True \\ Predicted", "0", "1"] and len(df) == 10
    spec = auto_spec(SYN / "confusion_matrix.csv")
    assert spec.heatmap is not None and spec.x.title == "Predicted" and spec.y.title == "True"
    res = render(spec)
    assert [t for _, t in res.tick_labels["y"]][:3] == ["0", "1", "2"] and not res.overlaps
    cells = [t for t in res.ax.texts]
    assert len(cells) == 100 and cells[0].get_text() == str(int(df.iloc[0, 1]))
    spec.heatmap = spec.heatmap.model_copy(update={"normalize": "row"})
    res = render(spec)
    assert float(res.ax.texts[0].get_text()) == pytest.approx(df.iloc[0, 1] / df.iloc[0, 1:].sum() * 100, abs=0.06)


def test_heatmap_in_gui_and_back_to_lines(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "confusion_matrix.csv"))
    assert w.session.spec.heatmap is not None and w.plots.rowCount() == 0
    assert w.norm_box.isVisibleTo(w) and not w.stack_box.isVisibleTo(w)
    w.norm_box.setCurrentIndex(w.norm_box.findData("row"))
    w.refresh()
    assert w.session.spec.heatmap.normalize == "row" and "." in w.session.result.ax.texts[0].get_text()
    assert "heatmap" in w.file_label.text()
    w.on_role("0", "y")
    assert w.session.spec.heatmap is None and "heatmap" not in w.file_label.text()
    w.close()


# ---------------------------------------------------------------- B-013 stacked spectra
def test_spectra_stacked_with_names():
    spec = auto_spec(SYN / "raman_series.csv")
    offs = [s.y_offset for s in spec.series]
    assert offs == sorted(offs) and len(set(offs)) == 4 and spec.y.title == "Intensity (a.u.)"
    res = render(spec)
    names = [t.get_text() for t in res.ax.texts]
    assert names == ["As-grown", "200 C", "300 C", "400 C"] and not res.ax.artists   # no legend box
    assert not res.overlaps and all(not t for _, t in res.tick_labels["y"])


def test_gui_stack_toggle(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "raman_series.csv"))
    assert w.stack_box.isChecked()
    w.stack_box.setChecked(False)
    w.refresh()
    assert not any(s.y_offset for s in w.session.spec.series)
    w.load_file(str(SYN / "output_long.csv"))
    assert not w.stack_box.isChecked()
    w.stack_box.setChecked(True)
    w.refresh()
    assert len({s.y_offset for s in w.session.spec.series}) == len(w.session.spec.series)
    w.close()


# ---------------------------------------------------------------- B-010 names at the curves
@pytest.mark.parametrize("name", ["output_long.csv", "keithley_transfer_like.xls"])
def test_curve_names_instead_of_legend(name):
    from ncdlplot.core.spec import Legend
    spec = auto_spec(SYN / name)
    spec.legends = [Legend(loc="curves")]
    res = render(spec)
    labels = [s.label for s in spec.series if s.label and s.axis == "left"]
    assert sorted(t.get_text() for t in res.ax.texts) == sorted(labels) or \
        len(res.ax.texts) == len(labels)
    assert not res.ax.artists and not res.overlaps, res.overlaps


# ---------------------------------------------------------------- B-041 transistor numbers
def test_transfer_numbers():
    from ncdlplot.core.extract import transfer_numbers
    from ncdlplot.gui.session import Session
    vg = np.linspace(-2, 2, 81)
    i = 1e-12 + 1 / (1 / (1e-12 * 10 ** ((vg + 1.5) / 0.08)) + 1 / 1e-5)
    n = transfer_numbers(vg, i)
    assert n["ss_mv_dec"] == pytest.approx(80, rel=0.03) and n["on_off"] > 1e6
    assert transfer_numbers(vg, np.full(vg.size, 1e-9)) is None          # flat: not a transfer curve
    s = Session()
    s.load(str(SYN / "b1500_like.csv"))
    s.render()
    (name, txt), = s.device_numbers()
    assert "SS 25" in txt and "on/off" in txt                            # synthetic SS = 250 mV/dec
    s.load(str(SYN / "memristor_iv.txt"))
    s.render()
    assert s.device_numbers() == []                                      # not a gate sweep


def test_preset_keeps_cdf_type(tmp_path):
    from ncdlplot.core import preset as presets
    from ncdlplot.gui.session import Session, series_key
    s = Session()
    s.load(str(SYN / "switching_variation.csv"))
    s.build()
    for se in s.spec.series:
        s.set_series(series_key(se), kind="line+symbol", stat="cdf")
    p = s.preset_from_current("Vset CDF")
    path = presets.save(p, tmp_path)
    t = Session()
    t.apply_preset(presets.load(path))
    t.load(str(SYN / "switching_variation.csv"))
    t.render()
    assert all(x.stat == "cdf" for x in t.spec.series) and t.spec.y.title == "Cumulative probability (%)"


def test_gauss_peak_fit_finds_centre_and_width():
    import numpy as np
    from ncdlplot.core import fits as F
    x = np.linspace(380, 420, 161)
    y = 5 + 100 * np.exp(-((x - 401.3) ** 2) / (2 * 2.2 ** 2)) + np.random.default_rng(0).normal(0, 1, x.size)
    r = F.fit(x, y, "gauss")
    assert abs(r.params["xc"] - 401.3) < 0.1 and abs(r.params["w"] - 2.2) < 0.1 and r.r2 > 0.99
    assert abs(r.params["FWHM"] - 2.35482 * r.params["w"]) < 1e-4
    assert F.format_params(r, "cm^{-1}", key_only=True) == [f"x_{{c}} = {r.params['xc']:.3g} cm^{{-1}}",
                                                             f"FWHM = {r.params['FWHM']:.3g} cm^{{-1}}"]


def test_histogram_with_normal_curve_and_percent_bars():
    from ncdlplot.core.spec import Axis, DataSource, FigureSpec, Series
    from ncdlplot.pipeline import render
    p = Path(__file__).resolve().parents[1] / "samples" / "synthetic" / "puf_hamming_distance.csv"
    s = Series(data="d", x="Inter Hamming Distance (%)", y="Inter Hamming Distance (%)", kind="bar", stat="hist",
               hist_norm="percent", fit="gauss", fit_text=True, color="#C080FF")
    spec = FigureSpec(name="hd", data={"d": DataSource(path=str(p))}, series=[s],
                      x=Axis(title="Inter Hamming Distance (%)"), y=Axis(title="Frequency (%)"))
    res = render(spec)
    f = res.fits[0]
    assert f["model"] == "normal" and abs(f["params"]["mean"] - 49.9) < 1.0 and abs(f["params"]["sd"] - 7.2) < 0.6
    texts = [t.get_text() for lg in res.ax.artists for t in getattr(lg, "get_texts", lambda: [])()]
    assert any(t.startswith("Mean: ") and t.endswith("%") for t in texts)
    assert any(t.startswith("Standard deviation: ") for t in texts)
    bars = [r.get_height() for r in res.ax.patches if r.get_gid() == "ncdl-bar"]
    assert abs(sum(bars) - 100.0) < 1e-6                     # percent bars add up to 100 %
