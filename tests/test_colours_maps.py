"""O-004: colour sets (rainbow, grey + highlight) and any table as a colour map."""
from pathlib import Path

from ncdlplot.gui.session import Session

SYN = Path(__file__).resolve().parents[1] / "samples" / "synthetic"


def test_rainbow_runs_violet_to_red_and_grey_highlights_the_last_curve():
    s = Session()
    s.load(SYN / "output_long.csv")
    s.palette = "rainbow"
    cols = [x.color for x in s.build().series]
    assert len(cols) == 5 and cols[0] != cols[-1]
    r0, b0 = int(cols[0][1:3], 16), int(cols[0][5:7], 16)
    r1, b1 = int(cols[-1][1:3], 16), int(cols[-1][5:7], 16)
    assert b0 > r0 * 0.9 and r1 > 200 and b1 < 60           # violet first, red last
    s.palette = "grey_highlight"
    cols = [x.color for x in s.build().series]
    assert cols[:-1] == ["#A0A0A0"] * 4 and cols[-1] == "#E00000"


def test_a_bare_matrix_becomes_a_black_and_white_map_with_numbered_cells():
    s = Session()
    s.load(SYN / "puf_bits.csv")
    s.heatmap = True
    s.heatmap_opts = {"force": True, "cmap": "Greys", "values": False, "colorbar": False}
    res = s.render()
    h = s.spec.heatmap
    assert h.cmap == "Greys" and not h.values and not h.colorbar and h.row_labels is None
    assert [t for _, t in res.tick_labels["x"]] == [str(i) for i in range(1, 9)]
    ys = [res.ax.yaxis.get_major_formatter()(v) for v in res.ax.get_yticks()]
    assert 3 <= len(ys) <= 12                                 # 48 rows: labelled every 5, not every row
    s.set_role(s.columns[0].name, "y")                        # picking columns leaves the map
    assert s.heatmap is False and "force" not in s.heatmap_opts


def test_a_bare_bit_matrix_opens_as_a_black_and_white_map_by_itself():
    s = Session()
    s.load(SYN / "puf_bits.csv")
    assert s.heatmap is True
    h = s.build().heatmap
    assert h.cmap == "Greys" and not h.values and not h.colorbar


def test_a_headerless_curve_table_stays_curves(tmp_path):
    p = tmp_path / "iv.csv"
    p.write_text("\n".join(f"{v:.2f},{v * 1e-6:.3e},{v * 2e-6:.3e},{v * 3e-6:.3e}" for v in
                           [i / 10 for i in range(-20, 21)]))
    s = Session()
    s.load(p)
    assert s.heatmap is False
