"""GUI: the column panel corrections and the quick controls, headless."""
import os
import sys
from pathlib import Path

import pytest

from ncdlplot.gui.session import Session

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "samples" / "synthetic"


def test_session_detects_and_user_fixes_x():
    s = Session()
    s.load(SYN / "memristor_iv.txt")
    assert s.roles == {"Voltage(V)": "x", "Current(A)": "y"}
    assert s.build().y.scale == "log"
    s.set_role("Current(A)", "x")          # "X is current"
    assert s.roles["Voltage(V)"] == "y"     # old X takes the Y place, one dropdown is enough
    spec = s.build()
    assert spec.series[0].x == "Current(A)" and spec.series[0].y == "Voltage(V)"


def test_swap_and_quantity_override():
    s = Session()
    s.load(SYN / "ltp_ltd.csv")
    s.swap_xy()
    assert s.build().series[0].x == "Conductance (uS)"
    s.swap_xy()
    s.set_quantity("Pulse Number", "time")
    assert s.build().series[0].x == "Pulse Number"


def test_axis_overrides_and_user_title_survive():
    s = Session()
    s.load(SYN / "transfer_keithley_like.csv")
    s.set_axis("y", scale="linear")
    s.set_axis("x", range=(-2, 2), major=1.0, title="V_{GS} (V)")
    spec = s.build()
    assert spec.y.scale == "linear" and spec.x.range == (-2, 2) and spec.x.title == "V_{GS} (V)"
    s.set_quantity("GateI", "current")      # auto titles refresh, the typed one stays
    assert s.build().x.title == "V_{GS} (V)"


def test_preview_equals_export(tmp_path):
    """Preview and export come from the same render: same canvas size."""
    s = Session()
    s.load(SYN / "output_long.csv")
    s.preview_png(100)
    files = s.export(tmp_path, formats=("svg",))
    from ncdlplot.core.checks import svg_size_pt
    w, h = svg_size_pt(files[0])
    assert abs(w - s.result.canvas_mm[0] * 72 / 25.4) < 0.05


pyside = pytest.importorskip("PySide6")


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_window_loads_and_reacts(app, tmp_path):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "memristor_iv.txt"))
    assert w.table.rowCount() == 2
    assert not w.preview.pixmap().isNull()
    assert w.plots.rowCount() == 1                      # one plotted column
    role = w.table.cellWidget(1, 2)                     # Current(A) role dropdown
    role.setCurrentIndex(role.findData("x"))            # user: X is current
    assert w.session.spec.series[0].x == "Current(A)"
    assert w.table.cellWidget(0, 2).currentData() == "y"
    kind = w.plots.cellWidget(0, 2)                     # per-column plot type
    kind.setCurrentIndex(kind.findData("scatter"))
    w.refresh()
    assert w.session.spec.series[0].kind == "scatter"
    d = w.axes.w["y"]                                   # axes grid: Y from/to/step
    d["from"].setText("-2"); d["to"].setText("2"); d["major"].setText("1")
    w.axes._emit("y")
    w.refresh()
    assert w.session.spec.y.range == (-2.0, 2.0) and w.session.spec.y.major == 1.0
    fp = w.figure_panel                                 # page mode: frame position
    fp.mode.setCurrentIndex(fp.mode.findData("page"))
    fp.cw.setValue(100); fp.ch.setValue(80); fp.fl.setValue(18); fp.ft.setValue(6)
    w.refresh()
    assert abs(w.session.result.canvas_mm[0] - 100) < 0.01
    got = w.copy_figure()
    if sys.platform == "win32":                     # F-024: native EMF + PNG + DIB (what PowerPoint pastes)
        from ncdlplot.gui.clipboard_win import formats_on_clipboard
        assert {"EMF", "PNG"} <= set(got), got
        on = formats_on_clipboard()
        assert "CF_ENHMETAFILE" in on and "PNG" in on, on
    else:
        from PySide6.QtWidgets import QApplication
        assert QApplication.clipboard().mimeData().hasFormat("image/png")  # no SVG on the clipboard
    w.close()


def test_line_symbol_default_abs_toggle_custom_quantity():
    from ncdlplot.pipeline import auto_spec
    sp = auto_spec(SYN / "transfer_keithley_like.csv")
    assert sp.series[0].kind == "line+symbol" and sp.series[0].every == 1         # F-009, F-018: every point
    assert auto_spec(SYN / "raman.csv").series[0].kind == "line"
    s = Session()
    s.load(SYN / "output_long.csv")
    s.set_axis("y", absolute=True)                                                 # F-011
    assert s.build().y.absolute is True
    s.render()
    s.set_quantity("Id (A)", "Mobility")                                           # F-012
    assert s.quantity("Id (A)") == "Mobility"
    s.set_quantity("Vg (V)", "voltage")
    assert s.quantity("Vg (V)") == "voltage"
    s.render()


def test_legend_label_edit_in_plots_table(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "output_long.csv"))
    item = w.plots.item(2, 1)
    item.setText("V_{GS} = 2 V (edited)")
    w.refresh()
    assert any(s.label == "V_{GS} = 2 V (edited)" for s in w.session.spec.series)
    assert "<sub>" in w.axes.preview["y"].text()
    w.close()


def test_presets_apply_save_and_reapply(tmp_path, monkeypatch):
    from ncdlplot.core import preset as presets
    monkeypatch.setattr(presets, "USER_DIR", tmp_path / "presets")
    names = [p.name for p, _, _ in presets.available()]
    assert "Transfer (log)" in names and "Output family" in names
    s = Session()
    tl = next(p for p, _, _ in presets.available() if p.name == "Transfer (log)")
    s.apply_preset(tl)                        # chosen before the file is dropped in
    s.load(SYN / "b1500_like.csv")
    spec = s.build()
    assert spec.y.scale == "log" and spec.y.absolute is True
    assert spec.series[0].kind == "line+symbol" and spec.series[0].color == "#000000"
    s.set_series(spec.series[0].y, color="#0000FF", marker="s")
    mine = s.preset_from_current("Transfer - lab")
    p = presets.save(mine)
    assert presets.load(p).series_styles[0]["color"] == "#0000FF"
    t = Session()
    t.apply_preset(presets.load(p))
    t.load(SYN / "transfer_keithley_like.csv")
    assert t.build().series[0].color == "#0000FF" and t.spec.series[0].marker == "s"
    assert [x.name for x, _, b in presets.available() if not b] == ["Transfer - lab"]


def test_output_preset_gradient(monkeypatch, tmp_path):
    from ncdlplot.core import preset as presets
    out = next(p for p, _, _ in presets.available() if p.name == "Output family")
    s = Session()
    s.apply_preset(out)
    s.load(SYN / "output_long.csv")
    cols = [x.color for x in s.build().series]
    assert cols[0] != cols[-1] and s.spec.series[0].kind == "line+symbol"


def test_reopen_saved_figure_and_edit(tmp_path):
    """B-026: a figure saved as json opens again with the same look (texts and shades kept)."""
    s = Session()
    s.load_figure(ROOT / "examples" / "R7a" / "Fig_R7a_e_time.json")
    res = s.render()
    assert res.limits["x"] == (0, 1.5) and len(s.spec.texts) == 2 and s.spec.shades
    s.set_axis("y", range=(0, 25))
    assert s.render().limits["y"] == (0, 25)
    assert len(s.spec.texts) == 2                   # still the saved figure


def test_undo_redo_snapshots():
    s = Session()
    s.load(SYN / "ltp_ltd.csv")
    snap = s.snapshot()
    s.set_axis("y", scale="log")
    s.set_series("Conductance (uS)", color="#FF0000")
    s.restore(snap)
    assert s.axis["y"] == {} and s.series_style == {}


def test_window_undo(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "ltp_ltd.csv"))
    d = w.axes.w["y"]
    d["from"].setText("0"); d["to"].setText("50")
    w.axes._emit("y")
    w.refresh()
    assert w.session.spec.y.range == (0.0, 50.0)
    w.undo()
    assert w.session.spec.y.range is None and d["from"].text() == ""
    w.redo()
    assert w.session.spec.y.range == (0.0, 50.0)
    w.close()


def test_right_axis_own_ticks():
    """F-007: the right axis takes its own range, step and minor ticks."""
    s = Session()
    s.load(SYN / "pulse_response.csv")
    s.set_axis("y2", range=(0, 6), major=2.0, minor=3, color="#0000FF")
    res = s.render()
    assert res.limits["y2"] == (0, 6)
    assert [p for p, _ in res.tick_labels["y2"]] == [0, 2, 4, 6]
    assert len(res.ax2.yaxis.get_minorticklocs()) == 9


def test_sheet_selector(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "multisheet_like.xlsx"))
    assert w.sheet_combo.isVisibleTo(w) and w.sheet_combo.currentText() == "Run1"
    assert len(w.session.spec.series) == 3
    w.close()


def test_category_file_in_gui(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "dataset_accuracy.csv"))
    assert [s.kind for s in w.session.spec.series] == ["bar", "bar"]
    assert w.session.png()[:4] == b"\x89PNG"
    w.close()


def test_keithley_run_picker(app):
    # B-029: Keithley files list run choices (all / latest / each run) instead of Data, Calc, Settings
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "keithley_transfer_like.xls"))
    items = [w.sheet_combo.itemText(i) for i in range(w.sheet_combo.count())]
    assert items == ["All runs", "Latest run", "Data", "Append1"]
    assert w.sheet_combo.currentText() == "All runs" and len(w.session.spec.series) == 4   # I_D + I_G per run
    w.sheet_combo.setCurrentText("Latest run")
    w.on_sheet()
    assert len(w.session.spec.series) == 2 and w.session.spec.data["d"].sheet == "Latest run"
    assert w.sheet_combo.currentText() == "Latest run"
    w.close()


def test_file_info_tab_shows_keithley_settings(app):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "keithley_transfer_like.xls"))
    text = w.info_view.toPlainText()
    assert text.startswith("Keithley 4200A-SCS") and "Voltage Sweep" in text
    w.close()


def test_error_role_switches_bars(app):
    from ncdlplot.gui.session import Session
    s = Session()
    s.load(str(SYN / "epoch_accuracy.csv"))
    assert s.roles["Std (%)"] == "yerr" and s.build().series[0].yerr == "Std (%)"
    s.set_role("Std (%)", "none")
    assert s.build().series[0].yerr is None
    s.set_role("Std (%)", "yerr")
    assert s.build().series[0].yerr == "Std (%)"


def test_new_features_survive_save_and_reopen(tmp_path, monkeypatch):
    from ncdlplot.gui.session import Session, series_key
    monkeypatch.chdir(ROOT)
    s = Session()
    s.load("samples/synthetic/ppf.csv")          # a relative path must still re-open from another folder
    s.build()
    s.set_series(series_key(s.spec.series[0]), fit="double_exp", fit_text=True, kind="scatter")
    r = s.render()
    s.export(tmp_path, "ppf", ("svg",))
    t = Session()
    t.load_figure(str(tmp_path / "ppf.json"))
    r2 = t.render()
    assert t.spec.series[0].fit == "double_exp" and r2.fits and r.limits == r2.limits


def test_round1_feedback_figure_axes_export(app, tmp_path):
    """F-019..F-026 (PI 2026-11-23): page mode applies, a small canvas shrinks the frame, cut-off text is named,
    one typed axis end works, the Quantity column is hidden, Export writes the chosen format."""
    from ncdlplot.gui.main_window import MainWindow, apply_light_theme
    apply_light_theme(app)
    w = MainWindow()
    w.load_file(str(SYN / "keithley_transfer_like.xls"))
    assert w.table.isColumnHidden(1)                                   # F-022
    w.refresh()                                                         # the preview shows the auto layout
    fp = w.figure_panel
    fp.mode.setCurrentIndex(fp.mode.findData("page"))                   # starts from the auto layout: fits
    w.on_figure()
    w.refresh()
    assert not [x for x in w.session.result.warnings if "outside the canvas" in x]
    fp.set_quiet([(fp.cw, 50.0), (fp.ch, 50.0)])
    fp.apply_btn.click()                                                # F-019: Apply
    w.refresh()
    assert abs(w.session.result.canvas_mm[0] - 50) < 0.01 and abs(w.session.result.canvas_mm[1] - 50) < 0.01
    assert "to fit the 50 x 50 mm canvas" in fp.status.text() and w.session.result.frame_mm[0] < 50
    fp.set_quiet([(fp.cw, 80.0), (fp.ch, 70.0), (fp.fw, 70.0), (fp.fh, 56.0), (fp.fl, 2.0), (fp.ft, 2.0)])
    fp.apply_btn.click()
    w.refresh()
    assert any("outside the canvas" in x for x in w.session.result.warnings)          # F-026 named
    assert fp.status.text().startswith("⚠")
    d = w.axes.w["x"]                                                   # F-020: only "From" typed
    d["from"].setText("-10")
    w.on_axis("x", w.axes.values("x"))
    w.refresh()
    assert w.session.spec.x.range == (-10.0, None)                     # F-029: the other end stays automatic
    assert tuple(w.session.result.ax.get_xlim()) == (-10.0, 20.0)
    files = w.export_to(tmp_path / "fig.pdf", ("pdf",))                 # F-025
    assert (tmp_path / "fig.pdf").exists() and not (tmp_path / "fig.png").exists()
    assert any(f.suffix == ".pdf" for f in files)
    files = w.export_to(tmp_path / "fig2.png")
    assert (tmp_path / "fig2.png").exists() and any(f.suffix == ".png" for f in files)
    assert w.save_ncdl(str(tmp_path / "fig.ncdl")).exists()
    assert app.palette().color(app.palette().ColorRole.Window).name().lower() == "#f3f3f3"   # F-023
    w.close()


def test_all_presets_share_the_canvas_height():
    # F-021 (PI): widths may differ, heights are the same
    from ncdlplot.core import preset as presets
    hs = {p.name: p.size.canvas_mm[1] for p, _, builtin in presets.available() if builtin and p.size}
    assert len(hs) >= 13 and set(hs.values()) == {83.36}
