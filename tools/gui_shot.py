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
    w.resize(1500, 920)
    w.show()
    w.load_file(str(ROOT / "samples" / "synthetic" / "output_long.csv"))
    shot(w, "output_auto")
    w.load_file(str(ROOT / "samples" / "synthetic" / "pulse_response.csv"))
    shot(w, "pulse_dual_axis")
