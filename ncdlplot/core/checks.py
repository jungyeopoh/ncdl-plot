"""Rule checks on an exported SVG (gates used by tests and the improvement loop)."""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from . import theme

PT_PER_MM = 72.0 / 25.4
SUBSCRIPT = 0.7  # matplotlib mathtext sub/superscript scale


def _style(el) -> dict:
    out = {}
    for part in (el.get("style") or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def svg_texts(svg_path: str | Path) -> list[dict]:
    """Every text run with family, weight and size (pt; matplotlib writes px at 72 dpi = pt)."""
    tree = ET.parse(svg_path)
    out = []
    for el in tree.iter():
        if not el.tag.endswith(("text", "tspan")):
            continue
        st = _style(el)
        font = st.get("font", "")
        size = st.get("font-size") or (re.search(r"([\d.]+)px", font).group(1) + "px" if "px" in font else None)
        if size is None:
            continue
        fam = st.get("font-family", font)
        weight = st.get("font-weight", "700" if "bold" in font or "700" in font else "")
        txt = "".join(el.itertext()).strip()
        out.append({"family": fam.strip("'\" "), "weight": weight, "size": float(size.rstrip("px")), "text": txt})
    return out


def svg_size_pt(svg_path) -> tuple[float, float]:
    root = ET.parse(svg_path).getroot()
    w, h = root.get("width"), root.get("height")
    if not (w.endswith("pt") and h.endswith("pt")):
        raise ValueError(f"SVG size not in pt: {w} x {h}")
    return float(w[:-2]), float(h[:-2])


def svg_frame_mm(svg_path) -> tuple[float, float]:
    """Size of the axes background patch (the frame) read back from the SVG."""
    root = ET.parse(svg_path).getroot()
    for g in root.iter():
        if g.tag.endswith("g") and g.get("id") == "patch_2":
            for p in g.iter():
                if p.tag.endswith("path"):
                    nums = [float(v) for v in re.findall(r"-?\d+\.?\d*", p.get("d", ""))]
                    xs, ys = nums[0::2], nums[1::2]
                    return (max(xs) - min(xs)) / PT_PER_MM, (max(ys) - min(ys)) / PT_PER_MM
    raise ValueError("frame patch not found")


def allowed_sizes(base_pt: float) -> list[float]:
    s = [r * base_pt for r in theme.FONT_RATIOS.values()]
    return s + [x * SUBSCRIPT for x in s]


def check_svg(svg_path, base_pt: float, extra_sizes=()) -> list[str]:
    """R-FONT-01/03 and R-EXP-02. Returns a list of violations (empty = pass)."""
    problems = []
    try:
        svg_size_pt(svg_path)
    except ValueError as e:
        problems.append(str(e))
    ok_sizes = allowed_sizes(base_pt) + list(extra_sizes) + [x * SUBSCRIPT for x in extra_sizes]
    for t in svg_texts(svg_path):
        if t["family"] not in ("Arial", "Liberation Sans"):
            problems.append(f"font '{t['family']}' in '{t['text']}' (R-FONT-01)")
        if t["weight"] not in ("700", "bold"):
            problems.append(f"weight '{t['weight']}' in '{t['text']}' (R-FONT-01)")
        if not any(abs(t["size"] - s) < 0.06 for s in ok_sizes):
            problems.append(f"size {t['size']} pt in '{t['text']}' not a rule ratio of base {base_pt} (R-FONT-03)")
    return problems


def check_ticks(res) -> list[str]:
    """R-AXIS-06: no tick label outside the axis range."""
    out = []
    for ax_name, labels in res.tick_labels.items():
        lo, hi = sorted(res.limits[ax_name])
        tol = (hi - lo) * 1e-6 if res.spec.__getattribute__(ax_name).scale == "linear" else hi * 1e-9
        for pos, lab in labels:
            if lab and not (lo - tol <= pos <= hi + tol):
                out.append(f"{ax_name} tick label '{lab}' at {pos} outside [{lo}, {hi}]")
    return out
