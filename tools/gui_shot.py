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
    for _ in range(3):
        QApplication.processEvents()
    w.grab().save(str(OUT / f"gui_{name}.png"))
    print("wrote", OUT / f"gui_{name}.png")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication(sys.argv)
    w = MainWindow()
    w.resize(1700, 940)
    w.show()
    w.load_file(str(ROOT / "samples" / "synthetic" / "output_long.csv"))
    shot(w, "output_auto")
    w.load_file(str(ROOT / "samples" / "synthetic" / "pulse_response.csv"))
    shot(w, "pulse_dual_axis")
    row = next(i for i, (p, _, _) in enumerate(w.preset_panel.items) if p and p.name == "Transfer (log)")
    w.preset_panel.list.setCurrentRow(row)       # pick a preset, then drop a file
    w.load_file(str(ROOT / "samples" / "synthetic" / "b1500_like.csv"))
    shot(w, "preset_transfer_log")
    row = next(i for i, (p, _, _) in enumerate(w.preset_panel.items) if p and p.name == "PPF (double-exp fit)")
    w.preset_panel.list.setCurrentRow(row)       # B-014: preset with a fit
    w.load_file(str(ROOT / "samples" / "synthetic" / "ppf.csv"))
    w.tabs.setCurrentIndex(0)
    shot(w, "preset_ppf_fit")
    w.preset_panel.list.setCurrentRow(0)
    w.load_file(str(ROOT / "samples" / "synthetic" / "dataset_accuracy.csv"))
    shot(w, "category_bars")
