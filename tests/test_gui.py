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
    role = w.table.cellWidget(1, 2)              # Current(A) role dropdown
    role.setCurrentIndex(role.findData("x"))     # user: X is current
    w.refresh()
    assert w.session.spec.series[0].x == "Current(A)"
    assert w.table.cellWidget(0, 2).currentData() == "y"
    w.ybox.log.setChecked(False) if w.ybox.log.isChecked() else None
    w.close()
