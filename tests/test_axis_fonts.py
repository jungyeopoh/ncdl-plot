"""UI-05: per-axis title size / bold and tick-number bold (Origin's axis dialog, Title & Format tabs)."""
from pathlib import Path

from matplotlib.mathtext import MathTextParser

from ncdlplot.gui.session import Session

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def _session(right=False):
    s = Session()
    s.load(SYN / "keithley_transfer_like.xls")
    if right:
        s.set_role("GateI", "y2")                 # gate leakage on the right axis
    return s


def _weights(text) -> set[str]:
    """'bold' / 'regular' of every glyph as drawn (mathtext parts included)."""
    s, ismath = text._preprocess_math(text.get_text())
    if not ismath:
        return {"bold" if text.get_fontweight() in ("bold", 700) else "regular"}
    glyphs = MathTextParser("path").parse(s, 72, text.get_fontproperties()).glyphs
    return {"bold" if "Bold" in g[0].style_name else "regular" for g in glyphs}


def _ticks(axis):
    out = [t.label2 if t.label2.get_visible() else t.label1 for t in axis.get_major_ticks()
           if t.label1.get_text() or t.label2.get_text()]
    assert out
    return out


def test_defaults_render_as_before_and_true_is_the_theme():
    s = _session()
    r = s.render()
    assert r.ax.xaxis.label.get_text() == "$V_{G}$ (V)"           # no font switch added when nothing is set
    assert _weights(r.ax.xaxis.label) == {"bold"} and _weights(_ticks(r.ax.yaxis)[0]) == {"bold"}
    before = s.png()
    for w in ("x", "y"):
        s.set_axis(w, title_bold=True, label_bold=True)
    assert s.png() == before                                       # bold forced = today's bold theme


def test_title_size_on_x_only():
    s = _session()
    y_size = s.render().ax.yaxis.label.get_fontsize()
    s.set_axis("x", title_size=12.0)
    r = s.render()
    assert r.ax.xaxis.label.get_fontsize() == 12.0 and r.ax.yaxis.label.get_fontsize() == y_size
    assert y_size != 12.0


def test_regular_title_and_numbers_including_mathtext():
    s = _session()
    s.set_axis("x", title_bold=False)
    s.set_axis("y", label_bold=False)                              # 10^-12 ... labels are mathtext
    r = s.render()
    assert _weights(r.ax.xaxis.label) == {"regular"}               # V, the subscript G and "(V)"
    assert _weights(r.ax.yaxis.label) == {"bold"}
    assert all(_weights(t) == {"regular"} for t in _ticks(r.ax.yaxis))
    assert all(_weights(t) == {"bold"} for t in _ticks(r.ax.xaxis))


def test_right_axis():
    s = _session(right=True)
    s.set_axis("y2", title_size=11.0, title_bold=False, label_bold=False)
    r = s.render()
    assert r.ax2 is not None
    lab = r.ax2.yaxis.label
    assert lab.get_fontsize() == 11.0 and _weights(lab) == {"regular"}
    assert all(_weights(t) == {"regular"} for t in _ticks(r.ax2.yaxis))
    assert _weights(r.ax.yaxis.label) == {"bold"} and all(_weights(t) == {"bold"} for t in _ticks(r.ax.yaxis))


def test_undo_preset_and_ncdl_keep_the_fonts(tmp_path):
    from ncdlplot.core import preset as presets
    s = _session()
    before = s.snapshot()
    s.set_axis("x", title_size=12.0, title_bold=False)
    s.set_axis("y", label_bold=False)
    after = s.snapshot()

    def check(sess):
        r = sess.render()
        assert r.ax.xaxis.label.get_fontsize() == 12.0 and _weights(r.ax.xaxis.label) == {"regular"}
        assert _weights(_ticks(r.ax.yaxis)[0]) == {"regular"}

    s.restore(before)
    assert s.render().spec.x.title_size is None
    s.restore(after)
    check(s)
    t = Session()                                                  # preset round trip
    t.apply_preset(presets.load(presets.save(s.preset_from_current("fonts UI-05"), tmp_path)))
    t.load(SYN / "keithley_transfer_like.xls")
    check(t)
    u = Session()                                                  # .ncdl re-open
    u.open_ncdl(s.save_ncdl(tmp_path / "fig.ncdl"))
    check(u)
    assert u.axis["x"]["title_bold"] is False and u.axis["y"]["label_bold"] is False


def test_window_title_font_row_and_ticks_dialog():
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from ncdlplot.gui.main_window import MainWindow, TicksDialog, tick_summary
    app = QApplication.instance() or QApplication([])
    w = MainWindow()
    w.load_file(str(SYN / "keithley_transfer_like.xls"))
    d = w.axes.w["x"]
    d["tsize"].setText("12")
    d["tbold"].setCurrentIndex(d["tbold"].findData(False))        # emits
    app.processEvents()
    assert w.session.axis["x"]["title_size"] == 12.0 and w.session.axis["x"]["title_bold"] is False
    dlg = TicksDialog(w, "Y", {"label_bold": False, "label_size": 9.0})
    assert dlg.values()["label_bold"] is False and tick_summary(dlg.values()) == "Ticks: regular numbers"
    w.axes.set_values("x", {})                                     # back to automatic shows empty / auto
    assert d["tsize"].text() == "" and d["tbold"].currentData() is None
    w.close()
