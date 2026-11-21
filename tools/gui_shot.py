"""Headless screenshots of the main window for visual review (benchmarks/out/gui_*.png)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from ncdlplot.gui.main_window import MainWindow  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "benchmarks" / "out"


def shot(w, name):
    w.refresh()
    QApplication.processEvents()
    w.grab().save(str(OUT / f"gui_{name}.png"))
    print("wrote", OUT / f"gui_{name}.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    w = MainWindow()
    w.resize(1400, 860)
    w.show()
    w.load_file(str(ROOT / "samples" / "synthetic" / "transfer_keithley_like.csv"))
    shot(w, "transfer_auto")
    role = w.table.cellWidget(1, 2)
    role.setCurrentIndex(role.findData("x"))  # user says: X is DrainI
    shot(w, "transfer_x_is_current")
