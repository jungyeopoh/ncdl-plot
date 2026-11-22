"""Preset schema v1 (core/preset.py): the file format users edit; old files convert, bad files explain."""
import json
from pathlib import Path

import pytest

from ncdlplot.core import preset as presets
from ncdlplot.core.preset import PresetError
from ncdlplot.gui.session import Session

ROOT = Path(__file__).resolve().parents[1]
SYN = ROOT / "samples" / "synthetic"


def test_version_0_files_are_converted_on_reading(tmp_path):
    old = {"name": "Old transfer", "x_quantity": "voltage", "y_quantity": "current", "kind": "line+symbol",
           "symbols_per_curve": 20, "palette": "origin"}
    f = tmp_path / "old.json"
    f.write_text(json.dumps(old))
    pr = presets.load(f)
    assert pr.schema_version == 1 and pr.x.quantity == "voltage" and pr.y.quantity == "current"
    saved = json.loads(presets.save(pr, tmp_path / "out").read_text())
    assert saved["schema_version"] == 1 and "x_quantity" not in saved and saved["x"] == {"quantity": "voltage"}


def test_every_builtin_preset_is_schema_v1_on_disk():
    for f in presets.BUILTIN_DIR.glob("*.json"):
        d = json.loads(f.read_text(encoding="utf-8"))
        assert d.get("schema_version") == 1, f.name
        assert presets.from_dict(d).name


def test_bad_files_are_listed_with_a_reason_not_hidden(tmp_path):
    (tmp_path / "newer.json").write_text(json.dumps({"schema_version": 9, "name": "From the future"}))
    (tmp_path / "typo.json").write_text(json.dumps({"schema_version": 1, "name": "Typo", "palete": "origin"}))
    (tmp_path / "rule.json").write_text(json.dumps({"schema_version": 1, "name": "Bad rule",
                                                    "styles": [{"when": {"colour": "red"}, "set": {}}]}))
    (tmp_path / "broken.json").write_text("{ not json")
    (tmp_path / "fine.json").write_text(json.dumps({"schema_version": 1, "name": "Fine"}))
    names = [p.name for p, _, builtin in presets.available(tmp_path) if not builtin]
    assert names == ["Fine"]
    msgs = "\n".join(presets.problems(tmp_path))
    assert "newer.json" in msgs and "update the program" in msgs
    assert "typo.json" in msgs and "palete" in msgs
    assert "rule.json" in msgs and "colour" in msgs
    assert "broken.json" in msgs and "not valid JSON" in msgs
    with pytest.raises(PresetError):
        presets.load(tmp_path / "typo.json")


def test_style_rules_by_meaning_change_the_look_of_matching_curves():
    pr = presets.from_dict({
        "schema_version": 1, "name": "Transfer, grey leakage",
        "x": {"quantity": "voltage", "terminal": "gate"},
        "y": {"quantity": "current", "terminal": ["drain", "gate"]},
        "palette": "origin",
        "styles": [{"when": {"quantity": "current", "terminal": "gate"},
                    "set": {"color": "#808080", "line_style": "dot"}},
                   {"when": {"terminal": "drain"}, "set": {"marker": "s"}}]})
    s = Session()
    s.apply_preset(pr)
    s.load(SYN / "transfer_keithley_like.csv")     # GateV, DrainI, GateI (noise), DrainV
    looks = {x.y: (x.color, x.line_style, x.marker) for x in s.build().series}
    assert looks["GateI"] == ("#808080", "dot", "none")
    assert looks["DrainI"][2] == "s" and looks["DrainI"][1] == "solid"


def test_group_colour_rule_and_default_leakage_look():
    pr = presets.from_dict({"schema_version": 1, "name": "T", "x": {"quantity": "voltage"},
                            "y": {"quantity": "current"}, "palette": "origin"})
    s = Session()
    s.apply_preset(pr)
    s.load(SYN / "keithley_transfer_like.xls")
    ser = s.build().series
    main = {tuple((c.col, str(c.value)) for c in x.where): x.color for x in ser if x.line_style != "dash"}
    for x in ser:
        if x.line_style == "dash":                 # I_G: dashed, no symbols, colour of its run's I_D
            assert x.marker == "none" and x.color == main[tuple((c.col, str(c.value)) for c in x.where)]


def test_terminal_is_a_preference_with_fallback():
    pr = presets.from_dict({"schema_version": 1, "name": "Output", "x": {"quantity": "voltage", "terminal": "drain"},
                            "y": {"quantity": "current", "terminal": "drain"}})
    s = Session()
    s.apply_preset(pr)
    s.load(SYN / "output_long.csv")                # Vd (drain, swept), Vg (gate, steps)
    assert next(k for k, v in s.roles.items() if v == "x") == "Vd (V)"
    t = Session()
    t.apply_preset(presets.from_dict({"schema_version": 1, "name": "x", "x": {"quantity": "voltage",
                                                                              "terminal": "top"}}))
    t.load(SYN / "memristor_iv.txt")               # no terminal names at all: still plotted against voltage
    xcol = next(k for k, v in t.roles.items() if v == "x")
    assert t.quantity(xcol) == "voltage"


def test_saved_preset_remembers_terminals(tmp_path):
    s = Session()
    s.load(SYN / "b1500_like.csv")
    s.build()
    pr = s.preset_from_current("Mine")
    d = json.loads(presets.save(pr, tmp_path).read_text())
    assert d["schema_version"] == 1 and d["x"] == {"quantity": "voltage", "terminal": "gate"}


def test_figures_and_ncdl_files_from_a_newer_program_are_refused_with_a_message(tmp_path):
    import zipfile
    from ncdlplot.core.spec import FigureSpec
    from ncdlplot.export import bundle
    f = tmp_path / "fig.json"
    f.write_text(json.dumps({"schema_version": "7.0", "name": "x"}))
    with pytest.raises(ValueError, match="newer NCDL Plot"):
        FigureSpec.load(f)
    n = tmp_path / "fig.ncdl"
    with zipfile.ZipFile(n, "w") as z:
        z.writestr("manifest.json", json.dumps({"format": "ncdl-figure/3"}))
        z.writestr("figure.json", "{}")
    with pytest.raises(ValueError, match="newer NCDL Plot"):
        bundle.open_bundle(n, tmp_path / "open")
