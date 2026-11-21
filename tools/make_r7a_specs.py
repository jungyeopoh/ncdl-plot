"""Generate the R7a (c)-(f) figure specs from the reference script's settings.

The specs are committed; this script documents how they were made. Geometry matches
the reference (5.4 x 4.4 in canvas, fixed margins); a frame-mode copy goes to the gallery.
"""
from pathlib import Path

from ncdlplot.core.spec import (Axis, Condition, DataSource, Export, FigureSpec, Legend, LegendEntry, RefLine,
                                Segment, Series, Shade, Size, Text)

OUT = Path(__file__).resolve().parents[1] / "examples" / "R7a"
IN = 25.4
CANVAS = Size(mode="canvas", canvas_mm=(5.4 * IN, 4.4 * IN),
              margins_mm=(0.19 * 5.4 * IN, 0.04 * 5.4 * IN, 0.17 * 4.4 * IN, 0.05 * 4.4 * IN), base_pt=15)
FRAME = Size(mode="frame", frame_mm=(0.77 * 5.4 * IN, 0.78 * 4.4 * IN), base_pt=15)
VGS = {-1.5: "#1B5E20", -1.4: "#5B7F1F", -1.3: "#A3A322", -1.2: "#E0B020", -1.1: "#F59A23",
       -1.0: "#F57224", -0.9: "#F0201E", -0.8: "#C00000", -0.7: "#F25050", -0.6: "#F57878", -0.5: "#F8A0A0"}
K = "#1A1A1A"


def ds(name):
    return DataSource(path=f"data/{name}")


def fig_c():
    series = []
    for v in sorted(VGS, reverse=True):
        series.append(Series(data="model", x="VDS_V", y=f"Imodel_VGS{v:+.1f}_uA", kind="line",
                             line_style="dash", line_width=2.4, color=VGS[v], z=3))
    for v in sorted(VGS):
        if v <= -0.8:
            series.append(Series(data="meas", x="VDS_V", y=f"Imeas_VGS{v:+.1f}_uA", kind="scatter", every=2,
                                 marker="o", marker_size=4.6, marker_edge_width=1.2, color=VGS[v], z=4))
    return FigureSpec(
        name="Fig_R7a_c_IV",
        data={"meas": ds("R7a_c_IV_measured.csv"), "model": ds("R7a_c_IV_model.csv")},
        series=series,
        x=Axis(title="V_{DS} (V)", range=(2.0, 4.0), major=0.5, decimals=1),
        y=Axis(title="I_{Dendrite} (\\mu A)", range=(0, 60), major=10),
        shades=[Shade(axis="x", range=(3.5, 4.0), label="Extrapolated", label_pos=(3.52, 57.0))],
        texts=[Text(text="Current Fitting Model", pos=(0.05, 0.93), size="label"),
               Text(text="V_{GS} = -0.5 V", pos=(2.05, 7.4), coords="data", size="legend", color="#E06060",
                    va="bottom"),
               Text(text="-1.5 V", pos=(3.72, 14.0), coords="data", size="legend", color=VGS[-1.5])],
        legends=[Legend(entries=[LegendEntry(label="Measured", kind="scatter", marker_size=6, marker_edge_width=1.4),
                                 LegendEntry(label="Model", kind="line", line_style="dash", line_width=2.4)],
                        loc="upper left", anchor=(0.03, 0.83))],
        size=CANVAS)


def fig_d():
    series = []
    lev_col = [(10, "#000000"), (15, "#FF0000"), (20, "#0000FF")]
    for lev, c in lev_col:
        vx = f"VDSextrap_I{lev}uA"
        series.append(Series(
            data="model", x="VGS_V", y=f"dVeff_I{lev}uA_V", kind="line", line_width=2.2, color=c, z=3,
            segments=[
                Segment(where=[Condition(col="VGS_V", op="<=", value=-0.8), Condition(col=vx, op="<", value=0.5)],
                        line_style="solid"),
                Segment(where=[Condition(col="VGS_V", op="<=", value=-0.8), Condition(col=vx, op=">=", value=0.5)],
                        line_style="dot"),
                Segment(where=[Condition(col="VGS_V", op=">", value=-0.8)], line_style="dash")]))
        series.append(Series(data="nodes", x="VGS_V", y=f"dVeff_I{lev}uA_V", kind="scatter", marker_size=7,
                             marker_edge_width=1.5, color=c, z=4))
    leg1 = Legend(entries=[LegendEntry(label=f"{lev} \\mu A", kind="line+symbol", color=c, line_width=2.2,
                                       marker_size=6.5, marker_edge_width=1.4) for lev, c in lev_col],
                  loc="upper left", title="Constant I_{D}")
    leg2 = Legend(entries=[LegendEntry(label="Measured nodes", kind="scatter", color=K, marker_size=6.5,
                                       marker_edge_width=1.4),
                           LegendEntry(label="Interpolation", kind="line", color=K, line_width=2.2),
                           LegendEntry(label="V_{GS} extrapolation", kind="line", color=K, line_width=2.2,
                                       line_style="dash"),
                           LegendEntry(label="V_{DS} extrapolation", kind="line", color=K, line_width=2.2,
                                       line_style="dot")],
                  loc="lower right", size="small")
    return FigureSpec(
        name="Fig_R7a_d_dVeff",
        data={"model": ds("R7a_d_dVeff_model.csv"), "nodes": ds("R7a_d_dVeff_measured_nodes.csv")},
        series=series,
        x=Axis(title="V_{GS} (V)", range=(-1.6, -0.4), major=0.2, decimals=1),
        y=Axis(title="\\Delta V_{eff} (V)", range=(-0.45, 0.35), major=0.2, first_major=-0.4, decimals=1),
        shades=[Shade(axis="x", range=(-0.8, -0.4), label="Extrapolated", label_pos=(-0.78, 0.33))],
        ref_lines=[RefLine(axis="y", value=0.0, width=1.0)],
        legends=[leg1, leg2], size=CANVAS)


def fig_e():
    return FigureSpec(
        name="Fig_R7a_e_time",
        data={"model": ds("R7a_e_time_model.csv"), "data": ds("R7a_e_time_data.csv")},
        series=[Series(data="model", x="tpw_ms", y="Imodel_uA", kind="line", line_width=2.6, color="#404040"),
                Series(data="data", x="tpw_ms", y="Ipeak_uA", kind="scatter", marker_size=8, marker_edge_width=1.8,
                       color="#FF2020")],
        x=Axis(title="Pulse Width, t_{pw} (ms)", range=(0, 1.5), major=0.5, minor=4, decimals=1),
        y=Axis(title="I_{D} (\\mu A)", range=(0, 20), major=5),
        shades=[Shade(axis="x", range=(1.0, 1.5))],
        texts=[Text(text="\\tau = 0.37 ms", pos=(0.30, 0.42), size="note", va="baseline"),
               Text(text="g_{0} = I_{0}/I_{sat} = 0.20", pos=(0.30, 0.33), size="note", va="baseline")],
        legends=[Legend(entries=[LegendEntry(label="Time Dynamic Device Model", kind="line", color="#404040",
                                             line_width=2.6),
                                 LegendEntry(label="Peak Current", kind="scatter", color="#FF2020", marker_size=7,
                                             marker_edge_width=1.6)], loc="lower right")],
        size=CANVAS)


def fig_f():
    style = {2.1: ("#F08080", "o"), 2.3: ("#E01818", "s"), 2.5: ("#8C0000", "^")}
    series, entries = [], []
    for vg, (c, mk) in style.items():
        series.append(Series(data="model", x="Vin_V", y=f"Model_Vg{vg:.1f}_kHz", kind="line", line_width=2.2,
                             color=c))
        series.append(Series(data="exp", x="Vin_V", y="Exp_kHz", kind="scatter", marker=mk, marker_size=7.5,
                             marker_edge_width=1.6, color=c,
                             where=[Condition(col="Vgate_V", op="==", value=vg, tol=1e-6)]))
        entries.append(LegendEntry(label=f"V_{{G}} = {vg:.1f} V", kind="line+symbol", color=c, marker=mk,
                                   line_width=2.2, marker_size=7, marker_edge_width=1.5))
    return FigureSpec(
        name="Fig_R7a_f_freq",
        data={"model": ds("R7a_f_freq_model.csv"), "exp": ds("R7a_f_freq_experiment.csv")},
        series=series,
        x=Axis(title="V_{IN} (V)", range=(5.4, 7.0), major=0.5, first_major=5.5, decimals=1),
        y=Axis(title="Firing Frequency (kHz)", range=(0, 50), major=10),
        texts=[Text(text="Symbols: Experiment\nLines: Simulation", pos=(0.04, 0.60), size="legend")],
        legends=[Legend(entries=entries, loc="upper left")], size=CANVAS)


if __name__ == "__main__":
    for f in (fig_c, fig_d, fig_e, fig_f):
        spec = f()
        spec.dump(OUT / f"{spec.name}.json")
        frame = spec.model_copy(update={"size": FRAME, "name": spec.name + "_frame"})
        frame.dump(OUT / f"{frame.name}.json")
        print("wrote", spec.name)
