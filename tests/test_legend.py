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
