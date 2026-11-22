"""F-008: Origin preview parser (frame, ticks, fonts) and the Origin-derived template presets."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import origin_figs  # noqa: E402

PAGE = (108.91, 83.36)          # mm, mapped onto a 10891 x 8336 logical window: 1 unit = 0.01 mm
FRAME = (1939, 960, 7411, 5965)  # left, top, w, h in 0.01 mm


def _rec(fn, words=b""):
    return struct.pack("<IH", (6 + len(words)) // 2, fn) + words


def synthetic_wmf(label_pt=11.0, title_pt=14.0) -> bytes:
    """A tiny Origin-like WMF: frame, inward ticks, numeric tick labels and an x title (SYNTHETIC)."""
    L, T, W, H = FRAME
    recs = [_rec(0x020B, struct.pack("<2h", 0, 0)), _rec(0x020C, struct.pack("<2h", round(PAGE[1] * 100), round(PAGE[0] * 100))),
            _rec(0x02FA, struct.pack("<HhhI", 0, 15, 0, 0)), _rec(0x012D, struct.pack("<H", 0))]
    pts = [(L, T + H), (L + W, T + H), (L + W, T), (L, T), (L, T + H)]
    recs.append(_rec(0x0214, struct.pack("<2h", pts[0][1], pts[0][0])))
    for x, y in pts[1:]:
        recs.append(_rec(0x0213, struct.pack("<2h", y, x)))
    for k in range(5):                                     # major ticks, 3.6 pt = 127 units, inward
        x = L + k * W // 4
        recs += [_rec(0x0214, struct.pack("<2h", T + H, x)), _rec(0x0213, struct.pack("<2h", T + H - 127, x))]

    def font(pt):
        h = -round(pt * 25.4 / 72 * 100)
        return _rec(0x02FB, struct.pack("<5h", h, 0, 0, 0, 700) + bytes(8) + b"Arial".ljust(32, b"\x00"))

    recs += [font(label_pt), _rec(0x012D, struct.pack("<H", 1))]
    for k in range(5):
        s = f"{k}".encode()
        s2 = s + (b"\x00" if len(s) % 2 else b"")
        recs.append(_rec(0x0521, struct.pack("<h", len(s)) + s2 + struct.pack("<2h", T + H + 450, L + k * W // 4)))
    recs += [font(title_pt), _rec(0x012D, struct.pack("<H", 2))]
    s = b"Voltage (V)"
    s2 = s + (b"\x00" if len(s) % 2 else b"")
    recs.append(_rec(0x0521, struct.pack("<h", len(s)) + s2 + struct.pack("<2h", T + H + 1100, L + W // 3)))
    recs.append(_rec(0x0000))
    body = b"".join(recs)
    header = struct.pack("<HHHIHIH", 1, 9, 0x0300, (18 + len(body)) // 2, 3, 64, 0)
    return header + body


def test_wmf_frame_ticks_and_fonts():
    d = origin_figs.parse_wmf(synthetic_wmf(), PAGE)
    rows = origin_figs.analyze(d)
    assert len(rows) == 1
    r = rows[0]
    assert abs(r["frame_w_mm"] - 74.11) < 0.05 and abs(r["frame_h_mm"] - 59.65) < 0.05
    assert abs(r["frame_left_mm"] - 19.39) < 0.05 and abs(r["frame_top_mm"] - 9.6) < 0.05
    assert r["tick_dir"] == "in" and abs(r["major_tick_pt"] - 3.6) < 0.05
    assert abs(r["tick_label_pt"] - 11.0) < 0.15 and abs(r["axis_title_pt"] - 14.0) < 0.15
    assert r["bold"] == 1.0 and r["font"] == "Arial"


@pytest.mark.parametrize("name,frame", [("Origin PI standard (frame 74 x 60 mm)", (74.11, 59.65)),
                                        ("Origin PI 100 x 80 page (frame 75 x 64 mm)", (74.66, 63.6)),
                                        ("Origin PI square (frame 55 x 58 mm)", (55.22, 58.19))])
def test_origin_template_presets_reproduce_the_frame(name, frame):
    from ncdlplot.core import preset as presets
    from ncdlplot.core.renderer import render
    from ncdlplot.core.spec import FrameStyle
    from ncdlplot.io.detect import auto_spec
    pr = next(p for p, _, _ in presets.available() if p.name == name)
    spec = auto_spec(ROOT / "samples" / "synthetic" / "memristor_iv.txt")
    spec = spec.model_copy(update={"size": pr.size, "frame": FrameStyle(**pr.frame),
                                   "x": spec.x.model_copy(update=pr.axis.get("x", {})),
                                   "y": spec.y.model_copy(update=pr.axis.get("y", {}))})
    res = render(spec, ROOT)
    assert abs(res.frame_mm[0] - frame[0]) < 0.1 and abs(res.frame_mm[1] - frame[1]) < 0.1
    assert abs(res.canvas_mm[0] - pr.size.canvas_mm[0]) < 0.1


def _baseline_gaps(res):
    fig, ax = res.fig, res.ax
    r = fig.canvas.get_renderer()
    bb = ax.get_window_extent(r)
    mm = fig.dpi / 25.4
    xl, yl = ax.xaxis.label, ax.yaxis.label
    xb = xl.get_transform().transform(xl.get_position())
    yb = yl.get_transform().transform(yl.get_position())
    return (bb.y0 - xb[1]) / mm, (bb.x0 - yb[0]) / mm


def test_title_offsets_fixed_and_pushed_clear_of_wide_labels():
    # B-009 / R-AXIS-09: title baseline at a fixed distance from the frame; moved out only when labels need it
    from ncdlplot.core.renderer import render
    from ncdlplot.io.detect import auto_spec
    lin = auto_spec(ROOT / "samples" / "synthetic" / "ltp_ltd.csv")
    lin = lin.model_copy(update={"x": lin.x.model_copy(update={"title_offset_mm": 9.7}),
                                 "y": lin.y.model_copy(update={"title_offset_mm": 9.6})})
    gx, gy = _baseline_gaps(render(lin, ROOT))
    assert abs(gx - 9.7) < 0.1 and abs(gy - 9.6) < 0.1
    log = auto_spec(ROOT / "samples" / "synthetic" / "keithley_transfer_like.xls")   # 10^-12 labels are wide
    log = log.model_copy(update={"y": log.y.model_copy(update={"title_offset_mm": 3.0})})
    res = render(log, ROOT)
    gx, gy = _baseline_gaps(res)
    assert gy > 3.5 and not any("title" in w for w in res.warnings)   # moved, not reported as a problem
    assert not res.overlaps
