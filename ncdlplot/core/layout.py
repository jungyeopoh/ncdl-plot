"""Physical sizing (brief 4.5), automatic margins, legend placement and overlap checks (R-LEG-04)."""
from __future__ import annotations

import numpy as np
from matplotlib.legend import Legend as MplLegend
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from matplotlib.transforms import Bbox, ScaledTranslation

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


def frame_mm_estimate(size) -> tuple[float, float]:
    """Frame size before layout: exact in frame mode and in canvas mode with margins; a guess otherwise."""
    if size.mode == "canvas" and size.canvas_mm and size.margins_mm:
        l, r, b, t = size.margins_mm
        return (max(size.canvas_mm[0] - l - r, 1.0), max(size.canvas_mm[1] - b - t, 1.0))
    if size.mode == "canvas" and size.canvas_mm:
        return (max(size.canvas_mm[0] * 0.7, 1.0), max(size.canvas_mm[1] * 0.7, 1.0))
    return tuple(size.frame_mm)


def anchor_from_mm(pos_mm, frame_mm) -> tuple[float, float]:
    """Legend top-left in mm from the frame's top-left -> axes fraction (matplotlib bbox_to_anchor)."""
    return (pos_mm[0] / frame_mm[0], 1.0 - pos_mm[1] / frame_mm[1])


def legend_boxes_mm(fig, ax, legends) -> list[tuple]:
    """(x, y, w, h) of each legend box in mm from the frame's top-left corner (x right, y down)."""
    if not legends:
        return []
    fig.draw_without_rendering()
    r = fig.canvas.get_renderer()
    a = ax.get_window_extent(r)
    k = 25.4 / fig.dpi
    out = []
    for lg in legends:
        b = lg.get_frame().get_window_extent(r) if lg.get_frame_on() else lg.get_window_extent(r)
        out.append(tuple(round(float(v), 2) for v in ((b.x0 - a.x0) * k, (a.y1 - b.y1) * k, b.width * k,
                                                       b.height * k)))
    return out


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


# ---------------------------------------------------------------- axis titles at a fixed distance (R-AXIS-09)
def _title_axes(ax, ax2, spec):
    out = []
    for which, a, axis in (("x", spec.x, ax.xaxis), ("y", spec.y, ax.yaxis),
                           ("y2", spec.y2, ax2.yaxis if ax2 is not None else None)):
        if axis is not None and a is not None and a.title_offset_mm is not None and a.title:
            out.append((which, axis))
    return out


def place_titles(fig, ax, ax2, spec, offsets: dict | None = None) -> None:
    """Put each axis title's baseline `title_offset_mm` from its frame edge (the way the PI's Origin graphs are
    measured: x title baseline 9.7 mm below the frame, y title baseline 9.6 mm left of it). Physical offsets,
    so they hold whatever the canvas size; titles without an offset keep matplotlib's automatic padding."""
    offsets = offsets or {}
    for which, axis in _title_axes(ax, ax2, spec):
        a = getattr(spec, which)
        off = offsets.get(which, a.title_offset_mm) * MM
        lab = axis.label
        if which == "x":
            axis.set_label_coords(0.5, 0.0, transform=ax.transAxes + ScaledTranslation(0, -off, fig.dpi_scale_trans))
            lab.set_va("baseline")
        else:
            host = ax if which == "y" else ax2
            x0, dx = (0.0, -off) if which == "y" else (1.0, off)
            axis.set_label_coords(x0, 0.5, transform=host.transAxes + ScaledTranslation(dx, 0, fig.dpi_scale_trans))
            lab.set_rotation_mode("anchor")
            lab.set_ha("center")
            lab.set_va("baseline")


def push_titles_clear(fig, ax, ax2, spec, gap_mm: float = 0.5) -> list[str]:
    """A fixed title offset must not run into wide tick labels (10^-12, -0.0005): move such a title out just
    enough and say so. Returns warnings; call after a layout pass, then lay out again."""
    fig.draw_without_rendering()          # tick labels are placed in a draw (canvas mode has no tight-bbox pass)
    r = fig.canvas.get_renderer()
    warns, new = [], {}
    dpi = fig.dpi
    for which, axis in _title_axes(ax, ax2, spec):
        tb = axis.label.get_window_extent(r)
        labs = [t.get_window_extent(r) for t in axis.get_ticklabels() if t.get_visible() and t.get_text()]
        if not labs:
            continue
        g = gap_mm * MM * dpi
        if which == "x":
            need = tb.y1 - (min(b.y0 for b in labs) - g)
        elif which == "y":
            need = tb.x1 - (min(b.x0 for b in labs) - g)
        else:
            need = (max(b.x1 for b in labs) + g) - tb.x0
        if need > 0:
            a = getattr(spec, which)
            new[which] = a.title_offset_mm + need / dpi / MM
            warns.append(f"{which} title moved out to {new[which]:.1f} mm (tick labels wider than the "
                         f"{a.title_offset_mm:.1f} mm title offset)")
    if new:
        place_titles(fig, ax, ax2, spec, {w: new.get(w, getattr(spec, w).title_offset_mm)
                                          for w, _ in _title_axes(ax, ax2, spec)})
    return warns


def outside_canvas(fig, axes, tol_mm: float = 0.3) -> list[str]:
    """F-026: in the page mode the canvas is fixed, so a long title or tick label can run off it. Name each
    text that does, with how far, so the PI can enlarge the canvas or move the frame."""
    fig.draw_without_rendering()          # labels get their final positions only in a draw
    r = fig.canvas.get_renderer()
    W, H = fig.bbox.width, fig.bbox.height
    mm = fig.dpi / 25.4
    out = []
    for ax in [a for a in axes if a is not None]:
        side = "right" if getattr(ax.yaxis, "get_label_position", lambda: "left")() == "right" else "left"
        items = [("x title", ax.xaxis.label), (f"{'right ' if side == 'right' else ''}y title", ax.yaxis.label)]
        items += [("x tick label", t) for t in ax.get_xticklabels()]
        items += [(f"{'right ' if side == 'right' else ''}y tick label", t) for t in ax.get_yticklabels()]
        seen = set()
        for name, t in items:
            if not t.get_visible() or not t.get_text() or name in seen:
                continue
            b = t.get_window_extent(r)
            over = {"left": -b.x0, "right": b.x1 - W, "bottom": -b.y0, "top": b.y1 - H}
            edge, d = max(over.items(), key=lambda kv: kv[1])
            if d / mm > tol_mm:
                seen.add(name)
                out.append(f"{name} outside the canvas by {d / mm:.1f} mm at the {edge}")
    return out

