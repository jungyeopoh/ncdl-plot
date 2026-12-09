"""F-032 (PI): columns of readings with no X column (RTN "1st..4th Layer (nA)") are plotted against the
read number (row 1..N), not the first column against the others."""
import os
from pathlib import Path

import numpy as np
import pytest

from ncdlplot.core.auto import READ_NUMBER
from ncdlplot.gui.session import Session
from ncdlplot.pipeline import auto_spec, render

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"
LAYERS = SYN / "layer_current.csv"
NAMES = [f"{n} Layer (nA)" for n in ("1st", "2nd", "3rd", "4th")]


def _check(spec):
    assert spec.x.title == READ_NUMBER and spec.x.scale == "linear"
    assert [s.y for s in spec.series] == NAMES and all(s.x == READ_NUMBER for s in spec.series)
    assert all(s.kind == "line" for s in spec.series)          # 80 reads > 40: a trace, not count -> scatter
    res = render(spec)
    xs = [ln.get_xdata() for ln in res.ax.lines]
    assert len(xs) == 4 and all(np.array_equal(x, np.arange(1, 81)) for x in xs)


def test_auto_spec_plots_layers_against_read_number():
    spec = auto_spec(LAYERS)
    assert spec.data["d"].formulas == {READ_NUMBER: "row"}     # the saved figure re-computes the X
    _check(spec)


def test_session_and_hand_picked_x():
    s = Session()
    s.load(LAYERS)
    assert all(s.roles[n] == "y" for n in NAMES) and s.row_x() == READ_NUMBER
    _check(s.build())
    s.set_role(NAMES[0], "x")                                  # an X chosen by hand: the old behaviour
    spec = s.build()
    assert s.row_x() is None and spec.x.title != READ_NUMBER and len(spec.series) == 3


def test_pasted_table_and_roles_note(tmp_path, monkeypatch):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from ncdlplot.gui.main_window import MainWindow
    from ncdlplot.io import loaders
    monkeypatch.setattr(loaders, "PASTE_DIR", tmp_path)
    app = QApplication.instance() or QApplication([])
    rows = LAYERS.read_text().splitlines()[1:]                 # the same table, copied from Excel
    w = MainWindow()
    assert w.paste_data("\r\n".join(r.replace(",", "\t") for r in rows) + "\r\n") is not None
    _check(w.session.spec)
    assert w.row_note.text() == "X: Read number (row index)" and not w.row_note.isHidden()
    w.close()
    app.processEvents()


def _csv(tmp_path, head, cols):
    p = tmp_path / "t.csv"
    p.write_text(",".join(head) + "\n" + "\n".join(",".join(f"{v:g}" for v in r) for r in zip(*cols)) + "\n")
    return p


def test_side_by_side_double_sweep_keeps_its_x(tmp_path):
    v = np.r_[np.linspace(0, 2, 21), np.linspace(2, 0, 21)[1:]]          # 0 -> 2 -> 0 V: not monotonic
    i = 1e-6 * v ** 2
    p = _csv(tmp_path, ["V (V)", "I (A)", "V (V).1", "I (A).1"], [v, i, v, 2 * i])
    spec = auto_spec(p)
    assert spec.x.title != READ_NUMBER and {s.x for s in spec.series} == {"V (V)", "V (V).1"}
    assert READ_NUMBER not in spec.data["d"].formulas


@pytest.mark.parametrize("name, x", [("transfer_keithley_like.csv", "GateV"), ("retention.csv", "Time (s)"),
                                     ("device_lrs_hrs.csv", "Device Number"), ("ltp_ltd.csv", "Pulse Number")])
def test_files_with_an_x_column_are_unchanged(name, x):
    spec = auto_spec(SYN / name)
    assert spec.series[0].x == x and spec.x.title != READ_NUMBER
