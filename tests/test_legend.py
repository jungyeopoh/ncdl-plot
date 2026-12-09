"""Legend place, border and fill (PI 11/23 18:44: Origin lets you move the legend, drop its border, fill it)."""
from pathlib import Path

from ncdlplot.core.spec import Legend
from ncdlplot.pipeline import auto_spec, render

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def _spec(**legend):
    spec = auto_spec(SYN / "keithley_transfer_like.xls")
    spec.legends = [Legend(**legend)]
    return spec


def test_custom_position_puts_the_top_left_corner_at_the_given_mm():
    res = render(_spec(pos_mm=(12.0, 30.0)))
    x, y, w, h = res.legends_mm[0]
    assert abs(x - 12.0) < 0.3 and abs(y - 30.0) < 0.3 and w > 5 and h > 5


def test_custom_position_holds_in_canvas_mode_too():
    spec = _spec(pos_mm=(5.0, 5.0))
    spec.size = spec.size.model_copy(update={"mode": "canvas", "canvas_mm": (108.91, 83.36),
                                             "margins_mm": (19.39, 15.41, 14.11, 9.6)})
    res = render(spec)
    assert abs(res.legends_mm[0][0] - 5.0) < 0.3 and abs(res.legends_mm[0][1] - 5.0) < 0.3


def test_border_off_keeps_a_white_fill_and_fill_none_is_transparent():
    res = render(_spec(frame=False, fill="#ffffff"))
    leg = [a for a in res.ax.get_children() if a.__class__.__name__ == "Legend"][0]
    fr = leg.get_frame()
    assert leg.get_frame_on() and fr.get_edgecolor()[3] == 0 and fr.get_facecolor()[:3] == (1.0, 1.0, 1.0)
    res2 = render(_spec(frame=True, fill="none", frame_color="#ff0000", frame_width=1.5))
    leg2 = [a for a in res2.ax.get_children() if a.__class__.__name__ == "Legend"][0]
    f2 = leg2.get_frame()
    assert f2.get_facecolor()[3] == 0 and f2.get_edgecolor()[:3] == (1.0, 0.0, 0.0) and f2.get_linewidth() == 1.5
    res3 = render(_spec(frame=False))                  # no border, no fill: plain text legend as before
    leg3 = [a for a in res3.ax.get_children() if a.__class__.__name__ == "Legend"][0]
    assert not leg3.get_frame_on()


def test_the_window_starts_custom_from_the_current_place(qtbot=None):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from ncdlplot.gui.main_window import MainWindow
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.load_file(SYN / "keithley_transfer_like.xls")
    before = w.session.result.legends_mm[0]
    assert abs(w.leg_x.value() - before[0]) < 0.05 and not w.leg_x.isEnabled()
    w.leg_loc.setCurrentIndex(w.leg_loc.findData("custom"))
    px, py = w.session.legend["pos_mm"]                # spin boxes show 0.1 mm
    assert abs(px - before[0]) <= 0.051 and abs(py - before[1]) <= 0.051
    w.refresh()
    assert w.leg_x.isEnabled()
    w.leg_y.setValue(before[1] + 10)
    w.refresh()
    assert abs(w.session.result.legends_mm[0][1] - (before[1] + 10)) < 0.3
    w.leg_frame.setChecked(False)
    w.leg_fill.setCurrentIndex(w.leg_fill.findData("none"))
    w.refresh()
    L = w.session.spec.legends[0]
    assert L.frame is False and L.fill == "none" and L.pos_mm is not None
    w.close()
    app.processEvents()


# ---------------------------------------------------------------- O-026: columns, title, hide, reorder
LAYERS = SYN / "layer_current.csv"            # F-032: four curves vs read number: 1st .. 4th Layer
Z, A, B, C = "1st Layer", "2nd Layer", "3rd Layer", "4th Layer"


def _session():
    from ncdlplot.gui.session import Session
    s = Session()
    s.load(LAYERS)
    return s


def _mpl_legend(s):
    res = s.render()
    leg = [a for a in res.ax.get_children() if a.__class__.__name__ == "Legend"][0]
    return leg, [t.get_text() for t in leg.get_texts()]


def test_hide_and_order_pick_the_entries():
    s = _session()
    assert _mpl_legend(s)[1] == [Z, A, B, C]
    s.set_legend_entries([(Z, True), (A, True), (B, False), (C, True)])
    assert s.legend == {"hide": [B]} and _mpl_legend(s)[1] == [Z, A, C]
    s.set_legend_entries([(C, True), (A, True), (Z, True), (B, False)])
    assert _mpl_legend(s)[1] == [C, A, Z]
    assert s.legend_entry_states() == [(C, True), (A, True), (Z, True), (B, False)]


def test_stale_labels_are_ignored():
    s = _session()
    s.legend = {"hide": ["gone"], "order": ["also gone", C]}
    assert _mpl_legend(s)[1] == [C, Z, A, B]


def test_columns_and_title():
    s = _session()
    s.legend = {"ncol": 2, "title": "Layer"}
    leg, texts = _mpl_legend(s)
    assert leg._ncols == 2 and leg.get_title().get_text() == "Layer" and texts == [Z, A, B, C]


def test_undo_preset_and_ncdl_keep_the_legend(tmp_path):
    from ncdlplot.core import preset as presets
    from ncdlplot.gui.session import Session
    s = _session()
    before = s.snapshot()
    s.legend = {"ncol": 2, "title": "Layer", "hide": [B], "order": [C, A]}
    want = _mpl_legend(s)
    assert want[1] == [C, A, Z]
    after = s.snapshot()
    s.restore(before)
    assert _mpl_legend(s)[1] == [Z, A, B, C]
    s.restore(after)
    assert _mpl_legend(s)[1] == [C, A, Z]
    t = Session()                                  # preset round trip
    t.apply_preset(presets.load(presets.save(s.preset_from_current("legend O-026"), tmp_path)))
    t.load(LAYERS)
    leg, texts = _mpl_legend(t)
    assert texts == [C, A, Z] and leg._ncols == 2 and leg.get_title().get_text() == "Layer"
    u = Session()                                  # .ncdl re-open, and still editable there
    u.open_ncdl(s.save_ncdl(tmp_path / "fig.ncdl"))
    leg, texts = _mpl_legend(u)
    assert texts == [C, A, Z] and leg._ncols == 2 and leg.get_title().get_text() == "Layer"
    assert u.legend_entry_states() == [(C, True), (A, True), (Z, True), (B, False)]
    u.set_legend_entries([(Z, True), (A, True), (B, True), (C, True)])
    assert _mpl_legend(u)[1] == [Z, A, B, C]


def test_window_controls(monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog
    from ncdlplot.gui.main_window import LegendEntriesDialog, MainWindow
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.load_file(LAYERS)
    assert w.leg_entries.text() == "Entries\u2026" and w.leg_ncol.value() == 1 and w.leg_title.text() == ""
    w.leg_ncol.setValue(2)
    w.leg_title.setText("Layer")
    w.leg_title.editingFinished.emit()

    def pick(dlg):                                 # untick B, move C to the top, OK
        dlg.list.item(2).setCheckState(Qt.Unchecked)
        dlg.list.setCurrentRow(3)
        for _ in range(3):
            dlg.move(-1)
        return QDialog.Accepted
    monkeypatch.setattr(LegendEntriesDialog, "exec", pick)
    w._last_push = 0.0                             # a separate undo step
    w.edit_legend_entries()
    assert w.leg_entries.text() == "Entries (1 hidden)"
    L = w.session.spec.legends[0]
    assert L.ncol == 2 and L.title == "Layer" and [e.label for e in L.entries] == [C, Z, A]
    w.undo()                                       # entries back; columns and title stay
    assert w.leg_entries.text() == "Entries\u2026" and w.session.spec.legends[0].entries == "auto"
    assert w.leg_ncol.value() == 2 and w.leg_title.text() == "Layer"
    w.undo()                                       # the quick spin box + title edits were one step
    assert w.leg_ncol.value() == 1 and w.leg_title.text() == ""
    w.close()
    app.processEvents()


def test_entries_dialog_shows_rendered_names():
    """UI-06: I_{G} shows as I with subscript G; ticks and order still come back as the plain notation."""
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    from ncdlplot.gui.main_window import LegendEntriesDialog, RichTextDelegate
    from ncdlplot.gui.session import Session
    app = QApplication.instance() or QApplication([])
    s = Session()
    s.load(SYN / "keithley_transfer_like.xls")
    s.render()
    dlg = LegendEntriesDialog(s.legend_entry_states())
    dlg.show()
    app.processEvents()
    d = dlg.list.itemDelegate()
    i = [r for r in range(dlg.list.count()) if "I_{G}" in dlg.list.item(r).text()][0]
    assert isinstance(d, RichTextDelegate) and "I<sub>G</sub>" in d.html(dlg.list.model().index(i, 0))
    dlg.list.item(i).setCheckState(Qt.Unchecked)
    dlg.list.setCurrentRow(i)
    dlg.move(-1)
    st = dlg.states()
    assert st[i - 1][0].startswith("I_{G}") and st[i - 1][1] is False
    dlg.close()
