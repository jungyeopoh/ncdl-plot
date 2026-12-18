"""Figure spec: the single source of truth. The GUI only edits a spec; the renderer draws it.

All lengths are physical: mm for sizes, pt for text, lines and markers.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field

from .. import RULES_VERSION, __version__
from . import theme

LineStyle = Union[Literal["solid", "dash", "dot", "dashdot", "none"], list[float]]
Marker = Literal["o", "s", "^", "v", "D", "+", "x", "none"]
FontSize = Union[Literal["tick", "title", "label", "legend", "note", "small", "letter"], float]
LegendLoc = Literal["upper left", "upper center", "upper right", "center left", "center",
                    "center right", "lower left", "lower center", "lower right", "auto",
                    "curves"]   # curves: each name written at the end of its own curve (R-TEXT-03, B-010)


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DataSource(Strict):
    path: str
    sheet: Optional[Union[str, int]] = None
    sha256: Optional[str] = None
    formulas: dict[str, str] = {}   # F-013: computed columns, applied in order after loading


class Condition(Strict):
    """Row filter `col op value`. Several conditions are combined with AND."""
    col: str
    op: Literal["==", "!=", "<", "<=", ">", ">="]
    value: Union[float, str]      # str: device / sample name in a text column (== and != only)
    tol: float = 1e-9


class Segment(Strict):
    """Piece of a line drawn with its own style (R-DATA-03); joined by one point (R-DATA-04)."""
    where: list[Condition]
    line_style: LineStyle
    join: bool = True


class Series(Strict):
    data: str
    x: str
    y: str
    label: Optional[str] = None
    kind: Literal["line", "scatter", "line+symbol", "bar", "box"] = "line"
    color: str = "#000000"
    marker: Marker = "o"
    marker_size: Optional[float] = None
    marker_edge_width: Optional[float] = None
    marker_fill: Literal["white", "filled", "none"] = "white"   # bar/box: filled = colour face, white = outline
    marker_edge_color: Optional[str] = None    # O-008: symbol outline colour (None = the curve colour)
    line_style: LineStyle = "solid"
    line_width: Optional[float] = None
    connect: Literal["straight", "spline", "step"] = "straight"   # O-009: how the line joins the points
    bar_width: float = Field(0.6, gt=0, le=1)   # B-012: share of the category spacing (all bars of a group)
    # O-002 box chart: one box per X value ("x", e.g. device number) or one box for this column ("series",
    # columns side by side); box 25-75 %, whiskers 1.5 IQR, median line, mean square; points = the values
    box_group: Literal["x", "series"] = "x"
    box_points: bool = False
    every: int = Field(1, ge=1)
    where: list[Condition] = []
    segments: list[Segment] = []
    x_factor: float = 1.0
    y_factor: float = 1.0
    abs_y: bool = False
    z: Optional[float] = None
    visible: bool = True
    arrows: Literal["none", "auto"] = "none"   # sweep-direction arrowheads on round-trip sweeps (B-006)
    axis: Literal["left", "right"] = "left"    # right = second y axis (B-005)
    yerr: Optional[str] = None                        # B-035: column with the ± error of y (same unit as y)
    yerr_minus: Optional[str] = None                  # O-029: column with the - error of y (then yerr = the + error);
                                                      # None = symmetric. Origin "Plus" / "Minus" error columns
    xerr: Optional[str] = None                        # O-007: column with the ± error of x
    error_style: Literal["bars", "band"] = "bars"     # O-007: band = shaded y ± error around the curve
    error_cap: Optional[float] = None                 # O-007: cap length in pt (None = from the symbol size, 0 = none)
    y_offset: float = 0.0                             # B-013: stacked spectra (added after factor and |y|)
    stat: Literal["none", "cdf", "hist"] = "none"     # B-015: distribution of the y values (x column unused)
    bins: Optional[int] = None                        # histogram bins (None = numpy 'auto')
    fit: Optional[Literal["linear", "exp", "double_exp", "saturation", "power", "gauss"]] = None   # B-014; gauss on a histogram = normal curve (O-001)
    hist_norm: Literal["count", "percent", "fraction"] = "count"   # histogram bar height (O-001)
    fit_range: Optional[tuple[float, float]] = None   # x range used and drawn (plotted units)
    fit_text: bool = False                            # parameter box on the figure


class Axis(Strict):
    title: str = ""
    # O-016 (Origin axis types): probability = normal probability axis (%); reciprocal = 1/x spacing (Arrhenius in T)
    scale: Literal["linear", "log", "probability", "reciprocal", "ln", "log2"] = "linear"
    range: Optional[tuple[Optional[float], Optional[float]]] = None   # F-029: one end None = that end automatic
    major: Optional[float] = None
    first_major: Optional[float] = None
    minor: Optional[int] = None
    decimals: Optional[int] = None
    reverse: bool = False
    tick_labels: bool = True
    title_offset_mm: Optional[float] = None
    color: Optional[str] = None            # title, tick labels and ticks of this axis (dual-Y colouring)
    absolute: Optional[bool] = None        # F-011: |value| for every series on this axis (None = per series)
    # F-029: tick numbers as 0.001 (decimal), 1E-3 (sci, Origin's scientific) or 10^-3 (pow10); auto = decimal on
    # linear axes, 10^n on log axes. On a log axis `major` is the number of decades between labelled ticks.
    format: Literal["auto", "decimal", "sci", "pow10"] = "auto"
    # UI-01 (Origin axis dialog, per axis): None / "none" = the figure's frame settings
    tick_dir: Optional[Literal["in", "out", "both"]] = None
    opposite: Literal["none", "ticks", "ticks+numbers"] = "none"   # ticks (and numbers) on top / right too
    label_rotation: Optional[float] = None    # degrees, tick numbers
    label_size: Optional[float] = None        # pt, tick numbers
    # UI-05 (Origin axis dialog, Title & Format): None = the theme (bold); True / False force bold / regular
    label_bold: Optional[bool] = None         # tick numbers
    title_size: Optional[float] = None        # pt, axis title (None = rule value)
    title_bold: Optional[bool] = None
    grid: Literal["none", "major", "both"] = "none"
    ticks: Optional[list[float]] = None       # custom major tick positions
    tick_texts: Optional[list[str]] = None    # texts for those positions (same count)


class FrameStyle(Strict):
    """Per-figure frame and tick settings (F-003). None = the rule value scaled with base size."""
    line_width: Optional[float] = None     # pt, frame line (R-AXIS-01)
    color: str = theme.FRAME_COLOR
    major_len: Optional[float] = None      # pt (R-AXIS-03)
    minor_len: Optional[float] = None
    tick_width: Optional[float] = None     # None = same as the frame line (PI: tick width = frame width)
    tick_dir: Literal["in", "out", "both"] = "in"   # R-AXIS-02


class Shade(Strict):
    axis: Literal["x", "y"] = "x"
    range: tuple[float, float]
    color: str = theme.SHADE_COLOR
    label: Optional[str] = None
    label_pos: Optional[tuple[float, float]] = None
    label_coords: Literal["data", "axes"] = "data"


class RefLine(Strict):
    axis: Literal["x", "y"] = "y"
    value: float
    color: str = theme.REF_COLOR
    width: Optional[float] = None
    style: LineStyle = [1.0, 2.0]
    label: Optional[str] = None            # O-003: written at the top end (x = value) or right end (y = value)


class Text(Strict):
    text: str
    pos: tuple[float, float]
    coords: Literal["axes", "data", "mm"] = "axes"   # mm: from the frame's top-left corner (x right, y down)
    size: FontSize = "label"
    color: str = "#000000"
    ha: Literal["left", "center", "right"] = "left"
    va: Literal["top", "center", "bottom", "baseline"] = "top"
    line_spacing: float = 1.3


class Arrow(Strict):
    """O-003: an arrow from `start` to `end` (the head), with an optional text at the start."""
    start: tuple[float, float]
    end: tuple[float, float]
    coords: Literal["data", "mm", "axes"] = "data"
    text: Optional[str] = None
    color: str = "#000000"
    width: Optional[float] = None          # pt (None = data line width)
    size: FontSize = "small"


class LegendEntry(Strict):
    label: str
    kind: Literal["line", "scatter", "line+symbol", "bar", "box"] = "line"
    color: str = "#000000"
    marker: Marker = "o"
    marker_size: Optional[float] = None
    marker_edge_width: Optional[float] = None
    marker_fill: Literal["white", "filled", "none"] = "white"
    marker_edge_color: Optional[str] = None
    line_style: LineStyle = "solid"
    line_width: Optional[float] = None


class Legend(Strict):
    entries: Union[Literal["auto"], list[LegendEntry]] = "auto"
    loc: LegendLoc = "auto"
    anchor: Optional[tuple[float, float]] = None
    # exact place: the legend box's top-left corner, in mm from the frame's top-left corner (x right, y down);
    # overrides loc / anchor. Negative or larger than the frame puts the legend outside the frame.
    pos_mm: Optional[tuple[float, float]] = None
    frame: bool = True                       # border line
    frame_color: Optional[str] = None        # border colour (None = axis colour)
    frame_width: Optional[float] = None      # border width in pt (None = axis line width)
    fill: Optional[str] = None               # background: None = white with a border, none without; "none" = transparent
    ncol: int = 1
    title: Optional[str] = None
    size: FontSize = "legend"
    visible: bool = True


class Size(Strict):
    mode: Literal["frame", "canvas"] = "frame"
    frame_mm: tuple[float, float] = theme.DEFAULT_FRAME_MM
    canvas_mm: Optional[tuple[float, float]] = None
    margins_mm: Optional[tuple[float, float, float, float]] = None  # left, right, bottom, top
    base_pt: float = theme.DEFAULT_BASE_PT
    pad_mm: float = 1.0
    scale_lines_with_base: bool = True


class Export(Strict):
    formats: list[Literal["svg", "pdf", "png", "tiff"]] = ["svg", "pdf", "png"]
    dpi: int = Field(600, ge=72)
    transparent: bool = False
    basename: Optional[str] = None


class Heatmap(Strict):
    """B-019: matrix as coloured cells (confusion matrix, conductance map)."""
    data: str
    columns: list[str] = []                 # matrix columns, left to right (default: every numeric column)
    row_labels: Optional[str] = None        # column holding the row names (None: 0, 1, 2 ...)
    normalize: Literal["none", "row", "all"] = "none"   # row: each true class sums to 100 %
    cmap: str = "Blues"
    vmin: Optional[float] = None
    vmax: Optional[float] = None
    values: bool = True                     # numbers printed in the cells
    decimals: Optional[int] = None
    colorbar: bool = True
    colorbar_title: str = ""


SPEC_SCHEMA = "0.1"      # bump when FigureSpec changes shape, and add the conversion step to migrate_spec()


def migrate_spec(d: dict) -> dict:
    """A saved figure (dict) from any older program -> the current FigureSpec shape. Figures from a newer
    program are refused with a message rather than misread. Add one `if` per format change here."""
    v = str(d.get("schema_version", "0.1"))
    try:
        newer = tuple(int(x) for x in v.split(".")) > tuple(int(x) for x in SPEC_SCHEMA.split("."))
    except ValueError:
        raise ValueError(f"figure file: unreadable schema_version '{v}'") from None
    if newer:
        raise ValueError(f"figure made by a newer NCDL Plot (figure format {v}, this program reads up to "
                         f"{SPEC_SCHEMA}); update the program")
    return d


class FigureSpec(Strict):
    schema_version: str = SPEC_SCHEMA
    rules_version: str = RULES_VERSION
    program_version: str = __version__
    name: str = "figure"
    notes: list[str] = []          # informational (e.g. columns left out); not drawn
    data: dict[str, DataSource] = {}
    series: list[Series] = []
    x: Axis = Axis()
    y: Axis = Axis()
    y2: Optional[Axis] = None      # right y axis, used when a series has axis="right"
    shades: list[Shade] = []
    ref_lines: list[RefLine] = []
    texts: list[Text] = []
    arrows: list[Arrow] = []
    heatmap: Optional[Heatmap] = None   # B-019: drawn instead of series when set
    legends: list[Legend] = [Legend()]
    frame: FrameStyle = FrameStyle()
    size: Size = Size()
    export: Export = Export()

    # ---------------------------------------------------------------- io
    @classmethod
    def load(cls, path: str | Path) -> "FigureSpec":
        return cls.model_validate(migrate_spec(json.loads(Path(path).read_text(encoding="utf-8"))))

    def dump(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")

    def to_json(self) -> str:
        return json.dumps(self.model_dump(mode="json", exclude_defaults=False), indent=2, ensure_ascii=False)

    def template(self) -> "FigureSpec":
        """Spec without data (P1 template): keeps size, axes, styles."""
        return self.model_copy(update={"data": {}, "series": []}, deep=True)


def set_path(spec: FigureSpec, dotted: str, value) -> FigureSpec:
    """Apply a `--set y.scale=log` style override and re-validate."""
    d = spec.model_dump(mode="json")
    keys = dotted.split(".")
    cur = d
    for k in keys[:-1]:
        cur = cur[int(k)] if isinstance(cur, list) else cur[k]
    last = keys[-1]
    if isinstance(cur, list):
        cur[int(last)] = value
    else:
        cur[last] = value
    return FigureSpec.model_validate(d)


def parse_value(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        if "," in text:
            return [parse_value(t) for t in text.split(",")]
        return text
