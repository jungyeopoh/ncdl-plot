"""PI 11/24 15:37: axes apply while typing and show the settings in force (F-029); change plot rows together
(F-030); say what each column is, e.g. Run (F-031)."""
import os
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ncdlplot.gui.main_window import MainWindow  # noqa: E402
from ncdlplot.gui.session import series_key  # noqa: E402

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def _window():
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.load_file(SYN / "keithley_transfer_like.xls")
    app.processEvents()
    return app, w


def test_axis_edits_apply_without_enter_and_wrong_numbers_wait():
    app, w = _window()
    d = w.axes.w["x"]
    d["title"].setFocus()
    QTest.keyClicks(d["title"], "Gate voltage (V)")
    QTest.qWait(1200)
    assert w.session.spec.x.title == "Gate voltage (V)"
    d["from"].setFocus()
    QTest.keyClicks(d["from"], "1e-")
    QTest.qWait(1000)
    assert w.session.spec.x.range is None and "c00" in d["from"].styleSheet()
    QTest.keyClick(d["from"], Qt.Key_Backspace)
    QTest.keyClick(d["from"], Qt.Key_Backspace)
    QTest.keyClick(d["from"], Qt.Key_Backspace)
    QTest.keyClicks(d["from"], "-5")
    QTest.qWait(1000)
    assert w.session.spec.x.range[0] == -5.0
    w.close()


def test_log_step_means_decades_and_number_formats():
    app, w = _window()
    w.session.set_axis("y", scale="log", major=2, format="sci")
    w.refresh()
    labels = [t for _, t in w.session.result.tick_labels["y"]]
    assert all("E" in t for t in labels) and len(labels) >= 3
    ex = [int(t.split("E")[1].replace("−", "-")) for t in labels]
    assert all(b - a == 2 for a, b in zip(ex, ex[1:]))
    assert w.axes.w["y"]["format"].currentData() == "sci" and w.axes.w["y"]["major"].text() == "2"
    w.session.set_axis("x", format="pow10", tick_labels=False)
    w.refresh()
    assert all(t == "" for _, t in w.session.result.tick_labels["x"]) and not w.axes.w["x"]["numbers"].isChecked()
    w.close()


def test_change_together_by_column_and_by_run():
    app, w = _window()
    series = w.session.spec.series
    ig = [s for s in series if s.y.startswith("Gate")]
    assert len(ig) >= 2
    w.scope_box.setCurrentIndex(w.scope_box.findData("column"))
    w.on_series(series_key(ig[0]), visible=False)                 # one click hides I_G of every run
    assert all(not s.visible for s in w.session.spec.series if s.y.startswith("Gate"))
    assert all(s.visible for s in w.session.spec.series if not s.y.startswith("Gate"))
    w.scope_box.setCurrentIndex(w.scope_box.findData("run"))
    first = w.session.spec.series[0]
    w.on_series(series_key(first), color="#123456")
    run = tuple((c.col, str(c.value)) for c in first.where)
    for s in w.session.spec.series:
        same = tuple((c.col, str(c.value)) for c in s.where) == run
        assert (s.color == "#123456") == same
    w.close()


def test_run_column_says_what_it_is():
    app, w = _window()
    rows = {w.table.item(i, 0).text(): w.table.item(i, 3).text() for i in range(w.table.rowCount())}
    assert rows["Run"].startswith("measurement repeat no.")
    assert "gate" in rows["GateV"] and "voltage" in rows["GateV"]
    assert "Append" in w.table.item(list(rows).index("Run"), 3).toolTip()
    w.close()


def test_y_right_column_only_with_a_right_axis():
    """Cycle 2026-11-26: the Y right column takes no room unless a column is on the right axis."""
    app, w = _window()
    w.refresh()
    assert w.session.spec.y2 is None
    assert w.axes.w["y2"]["title"].isHidden() and not w.axes.w["y"]["title"].isHidden()
    row = next(r for r in range(w.table.rowCount()) if w.table.item(r, 0).text() == "GateI")
    combo = w.table.cellWidget(row, 2)
    combo.setCurrentIndex(combo.findData("y2"))
    app.processEvents()
    w.refresh()
    assert w.session.spec.y2 is not None
    assert not w.axes.w["y2"]["title"].isHidden()


def test_colour_map_uses_reverse_numbers_step_and_greys_the_rest():
    """U-001 (UI audit): on a colour map the axis rows either work or are greyed out."""
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.load_file(SYN / "puf_bits.csv")
    app.processEvents()
    assert w.session.spec.heatmap is not None
    d = w.axes.w["y"]
    assert not d["scale"].isEnabled() and not d["from"].isEnabled() and d["reverse"].isEnabled()
    before = w.session.result.ax.get_ylim()
    d["reverse"].click()
    d["numbers"].click()
    d["major"].setText("4")
    d["major"].editingFinished.emit()
    app.processEvents()
    w.refresh()
    ax = w.session.result.ax
    assert tuple(ax.get_ylim()) == tuple(before[::-1])
    assert list(ax.get_yticks()) == list(range(0, 48, 4))
    assert all(t.get_text() == "" for t in ax.yaxis.get_ticklabels())


def test_colour_map_off_plots_the_columns():
    """U-001: unchecking 'heatmap (whole table)' on a bare matrix shows each column as a curve (not nothing)."""
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.show()
    w.load_file(SYN / "puf_bits.csv")
    app.processEvents()
    w.matrix_box.setChecked(False)
    app.processEvents()
    w.refresh()
    assert w.session.spec.heatmap is None and len(w.session.spec.series) == 8


def test_ticks_dialog_per_axis():
    """UI-01: Origin-style Ticks dialog per axis - direction, top side with numbers, size, rotation, grid, custom."""
    from ncdlplot.gui.main_window import TicksDialog
    app, w = _window()
    w.refresh()
    o = {"tick_dir": "out", "opposite": "ticks+numbers", "label_size": 9.0, "label_rotation": 45,
         "grid": "major", "ticks": [-10.0, 0.0, 10.0], "tick_texts": ["low", "V_{0}", "high"]}
    dlg = TicksDialog(w, "X", o)
    assert dlg.values() == {**o, "first_major": None, "label_bold": None}   # the dialog shows what is set
    w.axes.tick_opts["x"] = o
    w.axes._emit("x")
    app.processEvents()
    w.refresh()
    ax = w.session.result.ax
    assert [float(t) for t in ax.get_xticks()] == [-10.0, 0.0, 10.0]
    texts = [t.get_text() for t in ax.get_xticklabels()]
    assert texts[0] == "low" and "V" in texts[1]
    tick = ax.xaxis.get_major_ticks()[0]
    assert tick.tick2line.get_visible() and tick.label2.get_visible()     # top ticks and numbers
    assert tick.label1.get_rotation() == 45 and tick.label1.get_fontsize() == 9.0
    assert any(g.get_visible() for g in ax.get_xgridlines())
    assert not any(g.get_visible() for g in ax.get_ygridlines())
    # the grid shows it again after a re-sync (undo, re-open)
    w.axes.set_values("x", w.session.axis["x"])
    assert w.axes.tick_opts["x"]["grid"] == "major" and w.axes.w["x"]["ticks"].text().startswith("Ticks:")


def _frac(fig, xy_display):
    return xy_display[0] / fig.bbox.width, xy_display[1] / fig.bbox.height


def test_double_click_preview_jumps_to_its_control():
    """UI-02: Origin's double-click - title / numbers / legend / curve on the preview go to their control."""
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    app, w = _window()
    w.resize(1600, 1000)
    w.refresh()
    app.processEvents()
    res = w.session.result
    fig, ax = res.fig, res.ax
    r = fig.canvas.get_renderer()
    centre = lambda art: _frac(fig, ((art.get_window_extent(r).x0 + art.get_window_extent(r).x1) / 2,
                                    (art.get_window_extent(r).y0 + art.get_window_extent(r).y1) / 2))
    assert w.preview_hit(*centre(ax.xaxis.label)) == ("title", "x")
    assert w.preview_hit(*centre(ax.yaxis.label)) == ("title", "y")
    assert w.preview_hit(*centre(ax.get_yticklabels()[1])) == ("numbers", "y")
    from matplotlib.legend import Legend
    legend = next(c for c in ax.get_children() + list(fig.legends) if isinstance(c, Legend))
    assert w.preview_hit(*centre(legend)) == ("legend", None)
    s0 = next(c for c in ax.get_lines() if getattr(c, "_ncdl_series", None) == 2)
    xd, yd = s0.get_data()
    i = len(xd) // 3
    assert w.preview_hit(*_frac(fig, ax.transData.transform((xd[i], yd[i])))) == ("series", 2)
    # a real double-click on the shown picture lands on the X title field
    pm = w.preview.pixmap()
    dpr = pm.devicePixelRatio() or 1.0
    pw, ph = pm.width() / dpr, pm.height() / dpr
    fx, fy = centre(ax.xaxis.label)
    pos = QPoint(int((w.preview.width() - pw) / 2 + fx * pw), int((w.preview.height() - ph) / 2 + (1 - fy) * ph))
    QTest.mouseDClick(w.preview, Qt.LeftButton, Qt.NoModifier, pos)
    app.processEvents()
    assert w.focusWidget() is w.axes.w["x"]["title"] or w.axes.w["x"]["title"].hasFocus() \
        or "background: #fff3b0" in w.axes.w["x"]["title"].styleSheet()
    w.go_to(("series", 2))
    assert w.plots.currentRow() == 2
