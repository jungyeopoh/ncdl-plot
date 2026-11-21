"""GUI: the column panel corrections and the quick controls, headless."""
import os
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
    w.copy_figure()
    from PySide6.QtWidgets import QApplication
    assert QApplication.clipboard().mimeData().hasFormat("image/svg+xml")
    w.close()


def test_line_symbol_default_abs_toggle_custom_quantity():
    from ncdlplot.io.detect import auto_spec
    sp = auto_spec(SYN / "transfer_keithley_like.csv")
    assert sp.series[0].kind == "line+symbol" and sp.series[0].every > 1          # F-009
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
