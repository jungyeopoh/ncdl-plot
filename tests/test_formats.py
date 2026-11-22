"""Format 1 (formats/dataset.py): every importer's answer follows it, and the graph module needs nothing else."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from ncdlplot.core import auto
from ncdlplot.core.renderer import draw
from ncdlplot.formats.dataset import ColumnInfo, DataSet
from ncdlplot.io.importers import read_dataset

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "samples" / "synthetic"
PRIVATE = ROOT / "samples" / "private" / "RawData"


@pytest.mark.parametrize("path", sorted(p for p in SYN.iterdir() if p.is_file()), ids=lambda p: p.name)
def test_every_sample_reads_into_a_valid_data_set(path):
    ds = read_dataset(path)
    assert ds.validate() == []
    assert ds.format_version == "1"
    assert [c.name for c in ds.columns] == list(ds.table.columns)


@pytest.mark.skipif(not PRIVATE.exists(), reason="PI files are not in this checkout")
def test_pi_keithley_files_read_into_valid_data_sets():
    files = sorted(p for p in PRIVATE.rglob("*") if p.suffix.lower() in (".xls", ".xlsx"))[::10]
    bad = {f.name: read_dataset(f).validate() for f in files}
    assert not {k: v for k, v in bad.items() if v}


def test_validate_says_what_is_wrong_in_plain_words():
    df = pd.DataFrame({"Vg": [0.0, 1.0, 2.0], "Id": ["a", "b", "c"]})
    ds = DataSet(table=df, columns=[ColumnInfo("Vg", "Vg", "V", "volts", 1.0),
                                    ColumnInfo("Id", "Id", "A", "current", 1.0, terminal="drian")], kind="curves")
    msgs = "\n".join(ds.validate())
    assert "quantity 'volts' is not in formats/vocabulary.py" in msgs
    assert "terminal 'drian'" in msgs
    assert "numbers expected" in msgs
    assert "kind 'curves'" in msgs
    short = DataSet(table=df, columns=[ColumnInfo("Vg", "Vg", "V", "voltage", 1.0)])
    assert any("every table column once" in m for m in short.validate())


def test_a_data_set_built_by_hand_is_enough_for_the_graph_module():
    """What a user's own importer would return: no file, no Keithley, only format 1."""
    vg = np.linspace(-2, 2, 81)
    idr = 1e-12 + 1e-6 / (1 + np.exp(-4 * vg))
    ig = 1e-12 * (1 + 0.1 * np.sin(vg * 7))
    df = pd.DataFrame({"VG": vg, "ID": idr, "IG": ig})
    cols = [ColumnInfo("VG", "VG", "V", "voltage", 1.0, symbol="V_{G}", terminal="gate", features={"x_hint": True}),
            ColumnInfo("ID", "ID", "A", "current", 1.0, symbol="I_{D}", terminal="drain", features={"y_hint": True}),
            ColumnInfo("IG", "IG", "A", "current", 1.0, symbol="I_{G}", terminal="gate",
                       features={"y_hint": True, "secondary": True})]
    ds = DataSet(table=df, columns=cols)
    assert ds.validate() == []
    spec = auto.auto_spec(ds)
    assert spec.y.scale == "log" and spec.x.title.startswith("V_{G}")
    styles = {s.y: (s.line_style, s.marker, s.color) for s in spec.series}
    assert styles["IG"][0] == "dash" and styles["IG"][1] == "none" and styles["IG"][2] == styles["ID"][2]
    res = draw(spec, {"d": df})
    assert res.frame_mm[0] > 0 and not [w for w in res.warnings if "outside" in w]
    assert ds.columns[0].role == "unused"          # the recipe worked on a copy: format 1 stays as delivered


def _probe_csv(tmp_path):
    vg = np.linspace(-3, 3, 61)
    df = pd.DataFrame({"Vgs[V]": vg, "Ids[A]": 1e-12 + 1e-6 / (1 + np.exp(-3 * vg)), "Igs[A]": 1e-12 * (1 + 0.2 * np.sin(7 * vg))})
    p = tmp_path / "dev1.csv"
    p.write_text("# NCDL probe station\n" + df.to_csv(index=False), encoding="utf-8")
    return p


def test_a_users_importer_file_plugs_in_without_touching_the_program(tmp_path):
    from ncdlplot.core.renderer import draw
    from ncdlplot.io import importers
    folder = tmp_path / "importers"
    folder.mkdir()
    (folder / "probe.py").write_text((ROOT / "examples" / "importers" / "probe_station_csv.py").read_text())
    (folder / "broken.py").write_text("def matches(p):\n    return True\n")          # no read(): reported, skipped
    data = _probe_csv(tmp_path)
    assert importers.importer_for(data, folder).name.startswith("NCDL probe station")
    assert any("broken.py" in m and "read" in m for m in importers.problems(folder))
    ds = importers.read_dataset(data, user_dir=folder)
    assert ds.validate() == []
    assert [(c.quantity, c.terminal) for c in ds.columns] == [("voltage", "gate"), ("current", "drain"),
                                                              ("current", "gate")]
    spec = auto.auto_spec(ds)
    assert spec.x.title.startswith("V_{GS}") and spec.y.scale == "log"
    assert any(s.y == "IGS (A)" and s.line_style == "dash" for s in spec.series)
    draw(spec, {"d": ds.table})
    # without the user's importer the same file is still read as a plain table
    assert importers.importer_for(data, tmp_path / "none").origin == "built-in"


def test_an_importer_may_return_a_data_set(tmp_path):
    from ncdlplot.io import importers
    folder = tmp_path / "imp"
    folder.mkdir()
    (folder / "ds.py").write_text(
        "import numpy as np, pandas as pd\n"
        "from ncdlplot.formats.dataset import ColumnInfo, DataSet\n"
        "NAME = 'returns a DataSet'\n"
        "def matches(p):\n    return str(p).endswith('.mydat')\n"
        "def read(p, sheet=None):\n"
        "    t = np.arange(10.0)\n"
        "    df = pd.DataFrame({'t': t, 'G': 1e-6 * (1 + t)})\n"
        "    return DataSet(df, [ColumnInfo('t', 't', 's', 'time', 1.0, features={'x_hint': True}),\n"
        "                        ColumnInfo('G', 'G', 'S', 'conductance', 1.0, symbol='G', features={'y_hint': True})])\n")
    f = tmp_path / "a.mydat"
    f.write_text("x")
    ds = importers.read_dataset(f, user_dir=folder)
    assert ds.validate() == [] and ds.column("G").quantity == "conductance" and ds.info.get("importer")


def test_a_format_file_reads_a_new_csv_without_code(tmp_path):
    from ncdlplot.io import importers
    (tmp_path / "formats").mkdir()
    (tmp_path / "formats" / "probe.json").write_text((ROOT / "examples" / "formats" / "probe_station.json").read_text())
    (tmp_path / "formats" / "bad.json").write_text(json.dumps({"schema_version": 1, "name": "Bad", "match": {},
                                                               "columns": {"V": {"quantity": "volts"}}}))
    folder = tmp_path / "importers"                 # format files live next to it: tmp_path/formats
    data = _probe_csv(tmp_path)
    imp = importers.importer_for(data, folder)
    assert imp.name.startswith("NCDL probe station CSV (example format")
    assert any("bad.json" in m and "volts" in m for m in importers.problems(folder))
    ds = importers.read_dataset(data, user_dir=folder)
    assert ds.validate() == []
    assert [(c.symbol, c.terminal) for c in ds.columns] == [("V_{GS}", "gate"), ("I_{D}", "drain"), ("I_{G}", "gate")]
    assert ds.info["info"]["instrument"] == "probe station (example)"
    spec = auto.auto_spec(ds)
    assert spec.x.title.startswith("V_{GS}") and any(s.line_style == "dash" for s in spec.series)
    other = tmp_path / "plain.csv"                  # first line differs: the format file does not claim it
    other.write_text("Vgs[V],Ids[A]\n0,1e-9\n1,1e-8\n2,1e-7\n")
    assert importers.importer_for(other, folder).origin == "built-in"


def test_doubled_carriage_returns_keep_the_header(tmp_path):
    from ncdlplot.io.loaders import read_table
    p = tmp_path / "crcrlf.csv"
    p.write_bytes(b"Vg (V),Id (A)\r\r\n0,1e-9\r\r\n1,1e-8\r\r\n2,1e-7\r\r\n3,1e-6\r\r\n")
    assert list(read_table(p).columns) == ["Vg (V)", "Id (A)"]
