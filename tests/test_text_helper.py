"""UI-04: the x_ / x^ / αβ text helper (Origin text toolbar) types symbols into every figure-text field."""
import os
import warnings
from pathlib import Path

from matplotlib.mathtext import MathTextParser

from ncdlplot.gui.session import Session, series_key

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"
SYMBOLS = "°±×Ω≈Δ∆µ"


def _app():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _click(bar, ch):
    """The menu entry that types `ch` (Greek or Symbols section)."""
    [a for a in bar.menu.actions() if a.text().split(" ")[0] == ch][0].trigger()


def test_menu_has_the_symbols():
    _app()
    from ncdlplot.gui.main_window import NotationBar
    texts = {a.text().split(" ")[0] for a in NotationBar().menu.actions()}
    assert set("°±×Ω≈Δµ") <= texts


def test_omega_into_a_plots_label_reaches_the_legend():
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from ncdlplot.gui.main_window import MainWindow, NotationBar
    app = _app()
    w = MainWindow()
    w.show()
    w.load_file(SYN / "keithley_transfer_like.xls")
    bar = w.findChildren(NotationBar)[0]
    it = w.plots.item(0, 1)
    w.plots.setCurrentItem(it)
    w.plots.editItem(it)                                   # the label cell editor gets the focus
    app.processEvents()
    ed = bar.target
    assert ed is not None and ed.parent() is not None and ed.text() == it.text()
    ed.end(False)
    _click(bar, "Ω")
    QTest.keyClick(ed, Qt.Key_Return)
    app.processEvents()
    assert w.plots.item(0, 1).text().endswith("Ω")
    w.refresh()
    leg = [a for a in w.session.result.ax.get_children() if a.__class__.__name__ == "Legend"][0]
    assert any(t.get_text().endswith("Ω") for t in leg.get_texts())
    w.close()
    app.processEvents()


def test_annotation_dialog_has_its_own_helper():
    from ncdlplot.gui.main_window import AnnotationDialog
    app = _app()
    for kind, key in (("texts", "text"), ("ref_lines", "label"), ("arrows", "text")):
        dlg = AnnotationDialog(kind, {"text": "25 ", "label": "25 "} if kind != "arrows" else {"text": "25 "})
        dlg.show()
        app.processEvents()
        assert dlg.notation.target is dlg.w[key]           # typed into before any click on the field
        dlg.w[key].end(False)
        _click(dlg.notation, "°")
        assert dlg.w[key].text() == "25 °"
        dlg.close()


def test_titles_with_symbols_render_in_the_theme_font_without_warnings():
    s = Session()
    s.load(SYN / "keithley_transfer_like.xls")
    titles = {"x": "T (°C) ± 0.5", "y": "R (kΩ) ×10^{3}"}
    with warnings.catch_warnings():
        warnings.simplefilter("error")                     # 'Glyph ... missing from font' is a UserWarning
        for which, t in titles.items():
            s.set_axis(which, title=t)
        s.set_series(next(iter(s.series_style or {"k": 0})), label="≈ 25 °C, ΔV, ∆V")
        r = s.render()
        s.png()
    assert r.ax.xaxis.label.get_text() == titles["x"]      # plain text: nothing mangled
    y = r.ax.yaxis.label
    assert y.get_text() == "R (kΩ) $×10^{3}$"
    math, _ = y._preprocess_math(y.get_text())
    glyphs = MathTextParser("path").parse(math, 72, y.get_fontproperties()).glyphs
    drawn = {chr(g[2]) for g in glyphs}
    assert "×" in drawn and "¤" not in drawn     # no 'missing glyph' box in mathtext
    assert all(g[0].family_name == y.get_fontproperties().get_name() for g in glyphs)
    for ch in SYMBOLS:                                     # every helper symbol in sub/superscripts too
        s.set_axis("x", title=f"x_{{{ch}}}^{{{ch}}}")
        lab = s.render().ax.xaxis.label
        m, _ = lab._preprocess_math(lab.get_text())
        assert {chr(g[2]) for g in MathTextParser("path").parse(m, 72, lab.get_fontproperties()).glyphs} == {"x", ch}


def test_helper_insert_applies_at_once_and_undoes_in_one_step():
    """UI-07: no Enter needed after a helper insert (Plots name cell, legend title)."""
    from ncdlplot.gui.main_window import MainWindow, NotationBar
    app = _app()
    w = MainWindow()
    w.show()
    w.load_file(SYN / "keithley_transfer_like.xls")
    bar = w.findChildren(NotationBar)[0]
    it = w.plots.item(0, 1)
    old = it.text()
    w.plots.setCurrentItem(it)
    w.plots.editItem(it)
    app.processEvents()
    ed = bar.target
    ed.end(False)
    w._last_push = 0.0
    n = len(w.undo_stack)
    _click(bar, "Ω")                                       # no Enter, editor still open
    assert ed.isVisible() and ed.text() == old + "Ω"
    w.refresh()
    leg = [a for a in w.session.result.ax.get_children() if a.__class__.__name__ == "Legend"][0]
    assert any(t.get_text().endswith("Ω") for t in leg.get_texts())
    w.plots.setFocus()                                     # leaving the cell later adds no second step
    app.processEvents()
    assert len(w.undo_stack) == n + 1
    w.undo()
    assert w.plots.item(0, 1).text() == old
    w.leg_title.setFocus()                                 # legend title: applies without Enter too
    app.processEvents()
    _click(bar, "µ")
    w.refresh()
    assert w.session.spec.legends[0].title == "µ"
    w.close()
    app.processEvents()
