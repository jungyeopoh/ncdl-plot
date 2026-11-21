"""B-018: one recipe, many files -> same frame; failures are reported, not fatal."""
from pathlib import Path

import pytest

from ncdlplot.batch import batch_export, find_preset, summary
from ncdlplot.cli.main import main as cli
from ncdlplot.core.checks import svg_frame_mm

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def test_batch_same_frame_and_bad_file(tmp_path):
    bad = tmp_path / "broken.csv"
    bad.write_text("no numbers here\njust text\n", encoding="utf-8")
    files = [SYN / "output_long.csv", SYN / "b1500_like.csv", bad, SYN / "transfer_keithley_like.csv"]
    items = batch_export(files, find_preset("Transfer (log)"), tmp_path / "out", formats=("svg",))
    assert [bool(i.error) for i in items] == [False, False, True, False]
    frames = {tuple(round(v, 1) for v in svg_frame_mm(i.outputs[0])) for i in items if not i.error}
    assert len(frames) == 1                                  # same frame for every figure
    assert summary(items).startswith("3/4 figures written")


def test_batch_cli(tmp_path, capsys):
    rc = cli(["batch", str(SYN / "ltp_ltd.csv"), str(SYN / "retention.csv"), "-o", str(tmp_path), "--formats", "png"])
    assert rc == 0 and len(list(tmp_path.glob("*.png"))) == 2
    assert "2/2 figures written" in capsys.readouterr().out
    with pytest.raises(ValueError):
        find_preset("no such preset")


@pytest.fixture(scope="module")
def app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_gui_batch_uses_current_settings(app, tmp_path):
    from ncdlplot.gui.main_window import MainWindow
    w = MainWindow()
    w.load_file(str(SYN / "output_long.csv"))
    w.session.set_frame_mode(frame_mm=(60.0, 45.0))
    items = w.run_batch([str(SYN / "output_long.csv"), str(SYN / "multisheet_like.xlsx")], tmp_path, ("svg",))
    assert all(not i.error for i in items)
    for i in items:
        fw, fh = svg_frame_mm(i.outputs[0])
        assert abs(fw - 60) < 0.15 and abs(fh - 45) < 0.15
    w.close()


def test_paste_from_excel(app, tmp_path, monkeypatch):
    from ncdlplot.io import loaders
    monkeypatch.setattr(loaders, "PASTE_DIR", tmp_path)
    from PySide6.QtWidgets import QApplication
    from ncdlplot.gui import main_window
    from ncdlplot.gui.main_window import MainWindow
    monkeypatch.setattr(main_window.QMessageBox, "warning", lambda *a, **k: None)
    w = MainWindow()
    cells = "VG (V)\tID (A)\r\n" + "".join(f"{v / 10:g}\t{1e-9 * 10 ** (v / 10):g}\r\n" for v in range(-20, 21))
    QApplication.clipboard().setText(cells)
    p = w.paste_data()
    assert p is not None and p.parent == tmp_path
    assert w.session.spec.x.title.startswith("V") and w.session.spec.y.scale == "log"
    assert w.paste_data("only words\nno numbers\n") is None
    w.close()
