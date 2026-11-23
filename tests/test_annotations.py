"""O-003: annotations - texts (mm / data / frame), labelled reference lines, shaded ranges, arrows."""
from pathlib import Path

from ncdlplot.core.spec import Arrow, RefLine, Text
from ncdlplot.gui.session import Session
from ncdlplot.pipeline import auto_spec, render

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def _mm_of(fig, ax, xy_display):
    a = ax.get_window_extent()
    k = 25.4 / fig.dpi
    return ((xy_display[0] - a.x0) * k, (a.y1 - xy_display[1]) * k)


def test_text_and_arrow_in_mm_land_where_asked_and_labels_follow_lines():
    spec = auto_spec(SYN / "raman.csv")
    spec.ref_lines = [RefLine(axis="x", value=385.0, label="E^{1}_{2g}"), RefLine(axis="x", value=404.0, label="A_{1g}")]
    spec.texts = [Text(text="Read @ 0.2 V", pos=(4.0, 3.0), coords="mm")]
    spec.arrows = [Arrow(start=(20.0, 10.0), end=(30.0, 20.0), coords="mm", text="SET")]
    res = render(spec)
    fig, ax = res.fig, res.ax
    fig.draw_without_rendering()
    t = [x for x in ax.texts if x.get_text() == "Read @ 0.2 V"][0]
    x, y = _mm_of(fig, ax, ax.transAxes.transform(t.get_position()))
    assert abs(x - 4.0) < 0.2 and abs(y - 3.0) < 0.2
    ann = [x for x in ax.texts if x.get_text() == "SET"][0]
    hx, hy = _mm_of(fig, ax, ax.transAxes.transform(ann.xy))
    assert abs(hx - 30.0) < 0.2 and abs(hy - 20.0) < 0.2
    labels = {x.get_text() for x in ax.texts}
    assert {"$\\\\mathregular{E^{1}_{2g}}$", "$\\\\mathregular{A_{1g}}$"} & labels or \
        any("2g" in x for x in labels)


def test_session_keeps_annotations_in_the_ncdl_file(tmp_path):
    s = Session()
    s.load(SYN / "memristor_iv.txt")
    s.build()
    s.annotations["texts"].append({"text": "Read @ 0.2 V", "pos": (4.0, 3.0), "coords": "mm"})
    s.annotations["ref_lines"].append({"axis": "x", "value": 0.2, "label": "read"})
    s.annotations["arrows"].append({"start": (-1.5, 1e-4), "end": (-1.0, 1e-6), "coords": "data", "text": "RESET"})
    s.annotations["shades"].append({"axis": "x", "range": (1.0, 1.5), "label": "SET"})
    spec = s.build()
    assert len(spec.texts) == len(spec.ref_lines) == len(spec.arrows) == len(spec.shades) == 1
    s.render()
    out = s.save_ncdl(tmp_path / "fig.ncdl")
    t = Session()
    t.open_ncdl(out)
    again = t.build()
    assert again.arrows[0].text == "RESET" and again.ref_lines[0].label == "read" and again.texts[0].coords == "mm"
    assert t.annotations["shades"][0]["label"] == "SET"
