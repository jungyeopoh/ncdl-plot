"""F-016 step 1: a figure, all its data and the measured file in one .ncdl file."""
import zipfile
from pathlib import Path

import pytest

from ncdlplot.gui.session import Session, series_key
from ncdlplot.export import bundle

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


@pytest.fixture(autouse=True)
def _open_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(bundle, "OPEN_DIR", tmp_path / "opened")


def _roundtrip(tmp_path, name, edit=None):
    s = Session()
    s.load(str(SYN / name))
    s.build()
    if edit:
        edit(s)
    r = s.render()
    out = s.save_ncdl(tmp_path / "fig")
    t = Session()
    t.open_ncdl(out)
    r2 = t.render()
    return s, r, t, r2, out


def test_one_file_with_everything(tmp_path):
    def edit(s):                       # show 2 of 5 curves and only part of the x range
        for se in s.spec.series[2:]:
            s.set_series(series_key(se), visible=False)
        s.set_axis("x", range=(1.0, 3.0))
    s, r, t, r2, out = _roundtrip(tmp_path, "output_long.csv", edit)
    assert out.suffix == ".ncdl" and out.exists() and not list(tmp_path.glob("*.png"))
    names = zipfile.ZipFile(out).namelist()
    assert {"manifest.json", "figure.json", "data/table.csv", "preview.png",
            "data/original/output_long.csv"} <= set(names)
    assert r2.limits == r.limits and [x.visible for x in t.spec.series] == [x.visible for x in s.spec.series]
    assert len(t.df) == len(s.df)                                   # all rows, also outside 1-3 V
    t.set_axis("x", range=None)
    for se in t.spec.series:
        t.set_series(series_key(se), visible=True)
    assert len(t.render().ax.get_lines()) >= 5                       # hidden curves come back


@pytest.mark.parametrize("name", ["keithley_transfer_like.xls", "ppf.csv", "confusion_matrix.csv"])
def test_roundtrip_kinds(tmp_path, name):
    edit = (lambda s: s.set_series(series_key(s.spec.series[0]), fit="exp", fit_text=True)) \
        if name == "ppf.csv" else None
    s, r, t, r2, out = _roundtrip(tmp_path, name, edit)
    assert r2.limits == r.limits and len(r2.ax.get_lines()) == len(r.ax.get_lines())


def test_large_original_keeps_table_only(tmp_path, monkeypatch):
    monkeypatch.setattr(bundle, "MAX_ORIGINAL", 10)
    s, r, t, r2, out = _roundtrip(tmp_path, "b1500_like.csv")
    assert not any(n.startswith("data/original/") for n in zipfile.ZipFile(out).namelist())
    assert r2.limits == r.limits


def test_rejects_foreign_zip(tmp_path):
    z = tmp_path / "x.ncdl"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("hello.txt", "hi")
    with pytest.raises(ValueError):
        bundle.open_bundle(z)


def test_gui_ctrl_s_keeps_one_file(tmp_path):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    from ncdlplot.gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    w.load_file(str(SYN / "retention.csv"))
    out = w.save_ncdl(tmp_path / "ret.ncdl")
    w.load_figure(str(out))
    assert w.ncdl_path == out
    w.save_figure()                                                  # Ctrl+S
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == ["ret.ncdl"]
    w.close()


def test_exported_png_reopens(tmp_path):
    from PIL import Image
    s = Session()
    s.load(str(SYN / "output_long.csv"))
    r = s.render()
    files = s.export(tmp_path / "out", "fig", ("png",))
    png = next(f for f in files if f.suffix == ".png")
    im = Image.open(png)
    assert round(im.info["dpi"][0]) == 600                       # still a 600 dpi picture
    t = Session()
    t.open_ncdl(png)
    assert t.render().limits == r.limits and len(t.df) == len(s.df)
    plain = tmp_path / "plain.png"
    Image.new("RGB", (10, 10)).save(plain)
    with pytest.raises(ValueError):
        Session().open_ncdl(plain)
