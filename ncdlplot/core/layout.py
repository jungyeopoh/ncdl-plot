"""Physical sizing (brief 4.5), automatic margins, legend placement and overlap checks (R-LEG-04)."""
from __future__ import annotations

import numpy as np
from matplotlib.legend import Legend as MplLegend
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.text import Text
from matplotlib.transforms import Bbox

MM = 1.0 / 25.4
LOC_ORDER = ["upper left", "upper right", "lower right", "lower left", "upper center",
             "lower center", "center left", "center right", "center"]


def _extents(fig, ax):
    """Space needed outside the frame on each side (inches): left, right, bottom, top."""
    r = fig.canvas.get_renderer()
    tb = fig.get_tightbbox(r)
    W, H = fig.get_size_inches()
    p = ax.get_position()
    x0, x1, y0, y1 = p.x0 * W, p.x1 * W, p.y0 * H, p.y1 * H
    return max(x0 - tb.x0, 0), max(tb.x1 - x1, 0), max(y0 - tb.y0, 0), max(tb.y1 - y1, 0)


def apply_size(fig, ax, size, res) -> None:
    pad = size.pad_mm * MM
    if size.mode == "canvas" and size.canvas_mm and size.margins_mm:
        W, H = size.canvas_mm[0] * MM, size.canvas_mm[1] * MM
        l, r, b, t = (m * MM for m in size.margins_mm)
        fig.set_size_inches(W, H)
        ax.set_position((l / W, b / H, (W - l - r) / W, (H - b - t) / H))
    elif size.mode == "canvas" and size.canvas_mm:
        W, H = size.canvas_mm[0] * MM, size.canvas_mm[1] * MM
        fig.set_size_inches(W, H)
        l = r = b = t = 0.5
        for _ in range(4):
            ax.set_position((l / W, b / H, max(W - l - r, 0.2) / W, max(H - b - t, 0.2) / H))
            el, er, eb, et = _extents(fig, ax)
            l, r, b, t = el + pad, er + pad, eb + pad, et + pad
        ax.set_position((l / W, b / H, max(W - l - r, 0.2) / W, max(H - b - t, 0.2) / H))
    else:  # frame mode: frame fixed in mm, canvas grows to fit labels (R-EXP-03)
        fw, fh = size.frame_mm[0] * MM, size.frame_mm[1] * MM
        l = r = b = t = 0.6
        for _ in range(3):
            W, H = l + fw + r, b + fh + t
            fig.set_size_inches(W, H)
            ax.set_position((l / W, b / H, fw / W, fh / H))
            el, er, eb, et = _extents(fig, ax)
            nl, nr, nb, nt = el + pad, er + pad, eb + pad, et + pad
            if max(abs(nl - l), abs(nr - r), abs(nb - b), abs(nt - t)) < 1e-4:
                break
            l, r, b, t = nl, nr, nb, nt
        W, H = l + fw + r, b + fh + t
        fig.set_size_inches(W, H)
        ax.set_position((l / W, b / H, fw / W, fh / H))
    W, H = fig.get_size_inches()
    p = ax.get_position()
    res.frame_mm = (p.width * W / MM, p.height * H / MM)
    res.canvas_mm = (W / MM, H / MM)


# ---------------------------------------------------------------- data geometry
def data_points_display(ax, max_per_line: int = 4000) -> np.ndarray:
    """Display coordinates of every plotted point, with lines densified so a legend
    sitting on a line segment between two vertices is still detected."""
    pts = []
    lines = [ln for a in ax.figure.axes for ln in a.get_lines()]   # includes a twin (right) axis
    for ln in lines:
        if not isinstance(ln, Line2D) or not ln.get_visible():
            continue
        x, y = ln.get_xdata(orig=False), ln.get_ydata(orig=False)
        try:
            xy = ln.axes.transData.transform(np.column_stack([np.asarray(x, float), np.asarray(y, float)]))
        except ValueError:
            continue
        ok = np.all(np.isfinite(xy), axis=1)
        if ln.get_linestyle() not in ("None", "none", "") and len(xy) > 1:
            dense = []
            for i in range(len(xy) - 1):
                if ok[i] and ok[i + 1]:
                    seg = np.linspace(xy[i], xy[i + 1], max(2, int(np.hypot(*(xy[i + 1] - xy[i])) // 2) + 1))
                    dense.append(seg)
            if dense:
                d = np.vstack(dense)
                if len(d) > max_per_line:
                    d = d[:: len(d) // max_per_line + 1]
                pts.append(d)
        else:
            pts.append(xy[ok])
    for a in ax.figure.axes:   # B-012: bars count as data over their whole area (a 3 px grid)
        for r in a.patches:
            if not isinstance(r, Rectangle) or not r.get_visible() or r.get_gid() != "ncdl-bar":
                continue
            bb = r.get_window_extent()
            if not np.all(np.isfinite([bb.x0, bb.y0, bb.x1, bb.y1])) or bb.width <= 0 or bb.height <= 0:
                continue
            gx = np.linspace(bb.x0, bb.x1, max(2, int(bb.width // 3) + 1))
            gy = np.linspace(bb.y0, bb.y1, max(2, int(bb.height // 3) + 1))
            g = np.array(np.meshgrid(gx, gy)).reshape(2, -1).T
            pts.append(g[:: max(1, len(g) // 2000)])
    if not pts:
        return np.zeros((0, 2))
    return np.vstack(pts)


def _inside(pts: np.ndarray, bb: Bbox, shrink: float = 1.0) -> int:
    if pts.size == 0:
        return 0
    return int(np.sum((pts[:, 0] > bb.x0 + shrink) & (pts[:, 0] < bb.x1 - shrink) &
                      (pts[:, 1] > bb.y0 + shrink) & (pts[:, 1] < bb.y1 - shrink)))


def _text_boxes(fig, ax) -> list[Bbox]:
    r = fig.canvas.get_renderer()
    return [t.get_window_extent(r) for t in ax.texts if t.get_visible() and t.get_text()]


def best_legend_loc(fig, ax, handles, labels, kw, placed: list, res) -> str:
    """R-LEG-04: legend goes where it covers no data points, lines, texts or other legends."""
    r = fig.canvas.get_renderer()
    pts = data_points_display(ax)
    avoid = _text_boxes(fig, ax) + [lg.get_window_extent(r) for lg in placed]
    best, best_cost = LOC_ORDER[0], None
    for i, loc in enumerate(LOC_ORDER):
        lg = MplLegend(ax, handles, labels, loc=loc, **kw)
        lg.set_figure(fig)
        bb = lg.get_window_extent(r)
        cost = _inside(pts, bb) * 10 + sum(bb.overlaps(a) for a in avoid) * 1000 + i * 0.01
        if best_cost is None or cost < best_cost:
            best, best_cost = loc, cost
    if best_cost and best_cost >= 1:
        res.warnings.append(f"legend at '{best}' still covers data (no free corner); consider a manual position")
    return best


def overlap_report(fig, ax, legends) -> list[str]:
    """Warnings for annotations covering data or each other, and tick labels colliding."""
    r = fig.canvas.get_renderer()
    pts = data_points_display(ax)
    out = []
    boxes = [(f"text '{t.get_text()[:30]}'", t.get_window_extent(r)) for a in ax.figure.axes for t in a.texts
             if t.get_visible() and t.get_text()]
    boxes += [(f"legend {i + 1}", lg.get_window_extent(r)) for i, lg in enumerate(legends)]
    for name, bb in boxes:
        n = _inside(pts, bb, shrink=1.5)
        if n:
            out.append(f"{name} covers {n} data samples")
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            if boxes[i][1].overlaps(boxes[j][1]):
                out.append(f"{boxes[i][0]} overlaps {boxes[j][0]}")
    for axis in [a for x in ax.figure.axes for a in (x.xaxis, x.yaxis)]:
        labs = [t for t in axis.get_ticklabels() if t.get_visible() and t.get_text()]
        bbs = [t.get_window_extent(r) for t in labs]
        for i in range(len(bbs) - 1):
            if bbs[i].overlaps(bbs[i + 1]):
                out.append(f"tick labels '{labs[i].get_text()}' and '{labs[i + 1].get_text()}' collide")
    return out
