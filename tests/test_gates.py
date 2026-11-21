"""Acceptance gates from PROJECT_BRIEF section 8. Every loop cycle must pass these."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from PIL import Image

from ncdlplot.core import checks
from ncdlplot.core import ticks as T
from ncdlplot.core.renderer import render
from ncdlplot.core.spec import Axis, DataSource, FigureSpec, Series, Size
from ncdlplot.export.save import save

ROOT = Path(__file__).resolve().parents[1]
R7A = ROOT / "examples" / "R7a"
REF = ROOT / "tests" / "reference" / "R7a"
NAMES = ["Fig_R7a_c_IV", "Fig_R7a_d_dVeff", "Fig_R7a_e_time", "Fig_R7a_f_freq"]

sys.path.insert(0, str(ROOT / "tools"))
from compare import diff_score  # noqa: E402


def _render_save(spec, base_dir, out, fmt=("svg",)):
    res = render(spec, base_dir)
    save(res, out, formats=list(fmt), write_spec=False)
    return res, out / f"{spec.name}.{fmt[0]}"


@pytest.mark.parametrize("name", NAMES)
def test_r7a_reproduced(name, tmp_path):
    """Gate 4: spec files alone reproduce reference/expected (visually indistinguishable)."""
    spec = FigureSpec.load(R7A / f"{name}.json")
    res, png = _render_save(spec, R7A, tmp_path, ("png",))
    mean, frac, *_ = diff_score(REF / f"{name}.png", png)
    assert mean < 4.0 and frac < 0.025, (mean, frac)
    assert not res.overlaps, res.overlaps


@pytest.mark.parametrize("name", NAMES)
def test_svg_fonts_and_size(name, tmp_path):
    """Gate 1: Arial/Liberation Sans Bold only, sizes = base x rule ratios, SVG size in pt."""
    spec = FigureSpec.load(R7A / f"{name}.json")
    res, svg = _render_save(spec, R7A, tmp_path)
    assert checks.check_svg(svg, spec.size.base_pt) == []
    w, h = checks.svg_size_pt(svg)
    assert abs(w - res.canvas_mm[0] * checks.PT_PER_MM) < 0.05
    assert abs(h - res.canvas_mm[1] * checks.PT_PER_MM) < 0.05


def _synthetic(tmp_path, ymax):
    x = np.linspace(0, 1, 50)
    df = pd.DataFrame({"x": x, "y": ymax * x ** 2 + ymax * 1e-3})
    p = tmp_path / f"d{ymax}.csv"
    df.to_csv(p, index=False)
    return p


@pytest.mark.parametrize("ymax,scale", [(60, "linear"), (0.001, "linear"), (100, "log")])
def test_frame_fixed(ymax, scale, tmp_path):
    """Gate 2: frame mode keeps the frame at the set size (+-0.1 mm) for any tick label length."""
    p = _synthetic(tmp_path, ymax)
    spec = FigureSpec(name=f"f{ymax}{scale}", data={"d": DataSource(path=str(p))},
                      series=[Series(data="d", x="x", y="y")], y=Axis(title="I_{D} (A)", scale=scale),
                      x=Axis(title="V_{G} (V)"), size=Size(mode="frame", frame_mm=(60, 48), base_pt=8))
    res, svg = _render_save(spec, tmp_path, tmp_path)
    fw, fh = checks.svg_frame_mm(svg)
    assert abs(fw - 60) < 0.1 and abs(fh - 48) < 0.1, (fw, fh)
    assert checks.check_svg(svg, 8) == []


def test_ticks_inside_range():
    """Gate 3: no tick label outside the axis (the v0.1 '-0.4' case)."""
    majors = T.linear_majors(-1.55, -0.45, 0.2)
    assert all(-1.55 <= v <= -0.45 for v in majors)
    assert -0.4 not in majors
    assert len(T.log_minors(1e-3, 1e-1)) == 16          # 2..9 per decade
    assert T.linear_minors(0, 10, 2, 1) == [1, 3, 5, 7, 9]


@pytest.mark.parametrize("name", NAMES)
def test_tick_labels_checked(name):
    spec = FigureSpec.load(R7A / f"{name}.json")
    assert checks.check_ticks(render(spec, R7A)) == []


def test_minus_sign_and_decimals():
    assert T.format_linear(-0.4, 1) == "−0.4"
    assert T.format_linear(-0.0, 1) == "0.0"
    assert T.decimals_for([2.0, 2.5, 3.0], 0.5) == 1


def test_deterministic_svg(tmp_path):
    """Gate 5: same spec twice -> identical SVG."""
    spec = FigureSpec.load(R7A / "Fig_R7a_d_dVeff.json")
    _, a = _render_save(spec, R7A, tmp_path / "a")
    _, b = _render_save(spec, R7A, tmp_path / "b")
    assert a.read_bytes() == b.read_bytes()


def test_png_dpi_and_spec_metadata(tmp_path):
    spec = FigureSpec.load(R7A / "Fig_R7a_e_time.json")
    res = render(spec, R7A)
    save(res, tmp_path, formats=["png", "tiff", "svg"])
    im = Image.open(tmp_path / "Fig_R7a_e_time.png")
    assert round(im.info["dpi"][0]) == 600
    assert round(Image.open(tmp_path / "Fig_R7a_e_time.tiff").info["dpi"][0]) == 600
    meta = json.loads((tmp_path / "Fig_R7a_e_time.json").read_text())
    assert meta["rules_version"] == "0.1"
    assert "rules" in (tmp_path / "Fig_R7a_e_time.svg").read_text()


def test_y_headroom_and_whole_edge_symbols(tmp_path):
    """B-007: a curve reaching a nice value gets headroom; edge symbols are not cut by the frame."""
    p = tmp_path / "peak.csv"
    pd.DataFrame({"t": np.linspace(0, 1, 30), "y": np.linspace(0, 160, 30)}).to_csv(p, index=False)
    spec = FigureSpec(name="peak", data={"d": DataSource(path=str(p))},
                      series=[Series(data="d", x="t", y="y", kind="line"),
                              Series(data="d", x="t", y="y", kind="scatter")])
    res = render(spec, tmp_path)
    assert res.limits["y"][1] > 160          # line does not run along the top frame
    assert res.limits["y"][0] == 0           # zero baseline stays
    sc = [ln for ln in res.ax.get_lines() if ln.get_linestyle() == "None"]
    assert sc and not sc[0].get_clip_on()


def test_frame_style_overrides(tmp_path):
    """F-003: frame width/colour and tick length follow the spec; ticks take the frame width."""
    from ncdlplot.core.spec import FrameStyle
    spec = FigureSpec.load(R7A / "Fig_R7a_e_time.json")
    spec = spec.model_copy(update={"frame": FrameStyle(line_width=2.0, color="#0000FF", major_len=8.0, minor_len=4.0),
                                   "y": spec.y.model_copy(update={"color": "#FF0000"})})
    res = render(spec, R7A)
    ax = res.ax
    assert ax.spines["left"].get_linewidth() == 2.0
    t = ax.yaxis.get_major_ticks()[0].tick1line
    assert t.get_markersize() == 8.0 and t.get_markeredgewidth() == 2.0
    assert ax.yaxis.label.get_color() == "#FF0000"
