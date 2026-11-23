"""Default values taken from STYLE_RULES_v0.1.md. Rule IDs are cited next to each value.

Lengths for lines/ticks are given at base 15 pt and scaled by base/15 (scale_lines_with_base).
"""
from __future__ import annotations

import logging
import warnings
from functools import lru_cache

from matplotlib import font_manager

RULES_VERSION = "0.1"

# R-FONT-03: text size ratios relative to the base size
FONT_RATIOS = {
    "tick": 1.0,
    "title": 1.27,     # axis title
    "label": 1.0,      # in-frame description label (R-TEXT-01)
    "legend": 0.73,
    "note": 0.87,      # numeric annotations such as tau = 0.37 ms (R-TEXT-02)
    "small": 0.67,     # "Extrapolated" and similar (R-SHADE-02)
    "letter": 1.6,     # panel letter, preview sheets only (R-TEXT-04)
}

# Values at base 15 pt
AT15 = {
    "frame_lw": 1.5,          # R-AXIS-01
    "major_len": 6.5,         # R-AXIS-03
    "major_w": 1.5,
    "minor_len": 3.5,
    "minor_w": 1.2,
    "line_w": 2.4,            # R-DATA-05 (2.2-2.6)
    "ref_w": 1.0,             # R-DATA-05 reference line
    "marker_size": 6.5,       # R-DATA-01 (4.5-8)
    "marker_edge": 1.5,       # R-DATA-01 (1.2-1.8)
    "xtick_pad": 6.0,
    "ytick_pad": 5.0,
    "label_pad": 4.0,
}

FRAME_COLOR = "#1A1A1A"        # R-AXIS-01
SHADE_COLOR = "#DAE3F3"        # R-SHADE-01
SHADE_LABEL_COLOR = "#3A5A8C"  # R-SHADE-02
REF_COLOR = "#808080"          # R-DATA-05

# R-DATA-03: dash patterns in units of line width
DASHES = {
    "solid": None,
    "dash": (3.2, 1.6),
    "dot": (1.2, 1.4),
    "dashdot": (3.2, 1.4, 1.2, 1.4),
    "refdot": (1.0, 2.0),
}

# R-COLOR-02: Origin default categorical order
ORIGIN_COLORS = ["#000000", "#FF0000", "#0000FF", "#FF00FF", "#808000",
                 "#000080", "#8000FF", "#800080", "#800000", "#008080"]
# R-DATA-06: categorical series change colour and symbol together
MARKER_CYCLE = ["o", "s", "^", "v", "D", "o", "s", "^", "v", "D"]
# R-COLOR-01: ordered gradient for parameter sweeps (dark green -> red)
LAB_GRADIENT = ["#1B5E20", "#5B7F1F", "#A3A322", "#E0B020", "#F59A23",
                "#F57224", "#F0201E", "#C00000"]
LAB_GRADIENT_EXTRAP = ["#F25050", "#F57878", "#F8A0A0"]
# R-COLOR-03: intensity order within one hue
REDS3 = ["#F08080", "#E01818", "#8C0000"]
GREY = "#A0A0A0"                # O-004: the many curves behind a highlighted one
HIGHLIGHT = "#E00000"
# R-COLOR-04: single model line + measured points
SINGLE_LINE = "#404040"
SINGLE_POINTS = "#FF2020"

DEFAULT_BASE_PT = 10.0
DEFAULT_FRAME_MM = (70.0, 56.0)   # R-AXIS-08: about 1.25 : 1

logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
logging.getLogger("matplotlib.mathtext").setLevel(logging.ERROR)


@lru_cache(maxsize=1)
def font_family() -> tuple[str, bool]:
    """R-FONT-01: Arial Bold, else Liberation Sans Bold (same metrics). Returns (name, is_fallback)."""
    bold = {f.name for f in font_manager.fontManager.ttflist if f.weight in (700, "bold")}
    if "Arial" in bold:
        return "Arial", False
    if "Liberation Sans" in bold:
        return "Liberation Sans", True
    warnings.warn("Neither Arial Bold nor Liberation Sans Bold is installed; text will not match the rules.")
    return "DejaVu Sans", True


def scale(base_pt: float, scale_lines: bool = True) -> float:
    return base_pt / 15.0 if scale_lines else 1.0


def font_size(role_or_pt, base_pt: float) -> float:
    if isinstance(role_or_pt, (int, float)):
        return float(role_or_pt)
    return FONT_RATIOS[role_or_pt] * base_pt


def rc_params(base_pt: float, scale_lines: bool = True) -> dict:
    """matplotlib rcParams implementing R-FONT, R-AXIS and R-EXP defaults."""
    fam, _ = font_family()
    k = scale(base_pt, scale_lines)
    return {
        "font.family": fam, "font.weight": "bold", "font.size": base_pt,
        # R-FONT-02: sub/superscripts and Greek in the same upright bold font
        "mathtext.fontset": "custom", "mathtext.default": "bf",
        "mathtext.rm": f"{fam}:bold", "mathtext.bf": f"{fam}:bold",
        "mathtext.it": f"{fam}:bold", "mathtext.sf": f"{fam}:bold",
        "mathtext.fallback": None,
        "axes.labelweight": "bold", "axes.labelsize": FONT_RATIOS["title"] * base_pt,
        "axes.linewidth": AT15["frame_lw"] * k, "axes.edgecolor": FRAME_COLOR,
        "axes.labelpad": AT15["label_pad"] * k, "axes.unicode_minus": True,
        # R-AXIS-02: ticks inward, bottom and left only
        "xtick.direction": "in", "ytick.direction": "in",
        "xtick.top": False, "ytick.right": False,
        "xtick.major.size": AT15["major_len"] * k, "ytick.major.size": AT15["major_len"] * k,
        "xtick.minor.size": AT15["minor_len"] * k, "ytick.minor.size": AT15["minor_len"] * k,
        "xtick.major.width": AT15["major_w"] * k, "ytick.major.width": AT15["major_w"] * k,
        "xtick.minor.width": AT15["minor_w"] * k, "ytick.minor.width": AT15["minor_w"] * k,
        "xtick.major.pad": AT15["xtick_pad"] * k, "ytick.major.pad": AT15["ytick_pad"] * k,
        "xtick.labelsize": base_pt, "ytick.labelsize": base_pt,
        "xtick.color": FRAME_COLOR, "ytick.color": FRAME_COLOR,
        "xtick.labelcolor": "#000000", "ytick.labelcolor": "#000000",
        # R-LEG-01
        "legend.fontsize": FONT_RATIOS["legend"] * base_pt, "legend.frameon": True,
        "legend.edgecolor": FRAME_COLOR, "legend.fancybox": False, "legend.framealpha": 1.0,
        "legend.shadow": False, "legend.handlelength": 2.0, "legend.borderpad": 0.4,
        "legend.labelspacing": 0.3, "legend.title_fontsize": FONT_RATIOS["legend"] * base_pt,
        "patch.linewidth": AT15["frame_lw"] * k * 0.67,
        "lines.scale_dashes": True,
        # R-EXP-02
        "svg.fonttype": "none", "pdf.fonttype": 42, "svg.hashsalt": "ncdlplot",
        "savefig.facecolor": "white", "figure.facecolor": "white",
        "path.simplify": True, "path.simplify_threshold": 0.05,
    }
