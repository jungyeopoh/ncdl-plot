"""F-008: measure the PI's Origin graphs inside PPT figure sets (canvas, frame, fonts, lines).

Every Origin graph pasted into PowerPoint is an OLE object (Origin95.Graph / Origin50.Graph) with an EMF or WMF
preview. The preview holds what Origin drew: frame lines, ticks and texts with their fonts, at the Origin page
size. This tool reads those previews (no Origin needed) and writes, per graph:
  page size (mm), how large it is shown on the slide (mm, scale), layer frame(s) position + size (mm),
  tick label / axis title font size (pt), frame line width (pt), major tick length (pt), tick direction.

Input PPTs are PI files (samples/private/FigureSet); output goes to samples/private/f008 (never committed).
Only aggregate numbers (no data, no images) go into docs/templates.

  python tools/origin_figs.py [pptx ...]      -> samples/private/f008/origin_graphs.csv + previews/
"""
from __future__ import annotations

import csv
import math
import re
import struct
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIV = ROOT / "samples" / "private"
OUT = PRIV / "f008"
MM_PER_PT = 25.4 / 72
NS = {"a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
      "p": "http://schemas.openxmlformats.org/presentationml/2006/main"}


@dataclass
class Drawing:
    page_mm: tuple[float, float]
    segs: list = field(default_factory=list)    # (x0, y0, x1, y1, pen_width_mm, color) in mm, y down
    texts: list = field(default_factory=list)   # (x, y, text, em_pt, escapement_deg, weight, face, align)


# ---------------------------------------------------------------- EMF (GDI records)
class _Xf:
    """Affine transform (a, b, c, d, e, f): x' = a x + c y + e, y' = b x + d y + f."""
    def __init__(self, a=1.0, b=0.0, c=0.0, d=1.0, e=0.0, f=0.0):
        self.m = (a, b, c, d, e, f)

    def apply(self, x, y):
        a, b, c, d, e, f = self.m
        return a * x + c * y + e, b * x + d * y + f

    def mul(self, o: "_Xf") -> "_Xf":   # self then o
        a, b, c, d, e, f = self.m
        A, B, C, D, E, F = o.m
        return _Xf(a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E, e * B + f * D + F)


def parse_emf(b: bytes) -> Drawing:
    t, size = struct.unpack_from("<II", b, 0)
    if t != 1:
        raise ValueError("not an EMF")
    bounds = struct.unpack_from("<4i", b, 8)
    frame = struct.unpack_from("<4i", b, 24)
    dev_px = struct.unpack_from("<2i", b, 72)
    dev_mm = struct.unpack_from("<2i", b, 80)
    mmx, mmy = dev_mm[0] / dev_px[0], dev_mm[1] / dev_px[1]        # device pixel -> mm
    ox, oy = frame[0] / 100.0, frame[1] / 100.0
    d = Drawing(((frame[2] - frame[0]) / 100.0, (frame[3] - frame[1]) / 100.0))
    st = dict(world=_Xf(), mapmode=1, wext=(1, 1), worg=(0, 0), vext=(1, 1), vorg=(0, 0), pen=0.0, color=0,
              font=None, pos=(0, 0), align=0)
    stack, objs = [], {}

    def page(x, y):
        if st["mapmode"] in (7, 8):          # MM_ISOTROPIC / MM_ANISOTROPIC
            sx = st["vext"][0] / st["wext"][0] if st["wext"][0] else 1
            sy = st["vext"][1] / st["wext"][1] if st["wext"][1] else 1
            return (x - st["worg"][0]) * sx + st["vorg"][0], (y - st["worg"][1]) * sy + st["vorg"][1]
        return x, y

    def to_mm(x, y):
        X, Y = st["world"].apply(x, y)
        X, Y = page(X, Y)
        return X * mmx - ox, Y * mmy - oy

    def scale_mm():                            # logical unit -> mm (isotropic average)
        a, bb, c, dd, _, _ = st["world"].m
        sx = sy = 1.0
        if st["mapmode"] in (7, 8):
            sx = abs(st["vext"][0] / st["wext"][0]) if st["wext"][0] else 1
            sy = abs(st["vext"][1] / st["wext"][1]) if st["wext"][1] else 1
        return math.hypot(a, bb) * sx * mmx, math.hypot(c, dd) * sy * mmy

    def line(p0, p1):
        x0, y0 = to_mm(*p0)
        x1, y1 = to_mm(*p1)
        d.segs.append((x0, y0, x1, y1, st["pen"], st["color"]))

    off = 0
    while off + 8 <= len(b):
        t, size = struct.unpack_from("<II", b, off)
        if size < 8 or off + size > len(b):
            break
        r = off + 8
        if t == 14:                                        # EOF
            break
        elif t == 17:
            st["mapmode"] = struct.unpack_from("<I", b, r)[0]
        elif t == 9:
            st["wext"] = struct.unpack_from("<2i", b, r)
        elif t == 10:
            st["worg"] = struct.unpack_from("<2i", b, r)
        elif t == 11:
            st["vext"] = struct.unpack_from("<2i", b, r)
        elif t == 12:
            st["vorg"] = struct.unpack_from("<2i", b, r)
        elif t == 35:
            st["world"] = _Xf(*struct.unpack_from("<6f", b, r))
        elif t == 36:
            x = _Xf(*struct.unpack_from("<6f", b, r))
            mode = struct.unpack_from("<I", b, r + 24)[0]
            if mode == 1:
                st["world"] = _Xf()
            elif mode == 2:
                st["world"] = x.mul(st["world"])
            elif mode == 3:
                st["world"] = st["world"].mul(x)
            elif mode == 4:
                st["world"] = x
        elif t == 33:
            stack.append(dict(st))
        elif t == 34:
            n = struct.unpack_from("<i", b, r)[0]
            saved = None
            for _ in range(-n if n < 0 else 1):
                if stack:
                    saved = stack.pop()
            if saved:
                st.update(saved)
        elif t == 38:                                      # CREATEPEN
            ih, style, wx, wy, col = struct.unpack_from("<IIiiI", b, r)
            objs[ih] = ("pen", wx, col)
        elif t == 95:                                      # EXTCREATEPEN
            ih = struct.unpack_from("<I", b, r)[0]
            style, w, bstyle, col = struct.unpack_from("<IIII", b, r + 20)
            objs[ih] = ("pen", w if (style & 0x10000) else w, col)
        elif t == 82:                                      # EXTCREATEFONTINDIRECTW
            ih = struct.unpack_from("<I", b, r)[0]
            h, w, esc, ori, weight = struct.unpack_from("<5i", b, r + 4)
            face = b[r + 4 + 28: r + 4 + 28 + 64].decode("utf-16-le", "ignore").split("\x00")[0]
            objs[ih] = ("font", h, esc, weight, face)
        elif t == 37:                                      # SELECTOBJECT
            ih = struct.unpack_from("<I", b, r)[0]
            o = objs.get(ih)
            if o and o[0] == "pen":
                sxm, sym = scale_mm()
                st["pen"], st["color"] = abs(o[1]) * (sxm + sym) / 2, o[2]
            elif o and o[0] == "font":
                st["font"] = o
            elif ih & 0x80000000 and (ih & 0xFF) in (6, 7, 8):   # stock pens: white/black/null -> 1 px
                st["pen"] = 0.0
        elif t == 40:
            objs.pop(struct.unpack_from("<I", b, r)[0], None)
        elif t == 22:
            st["align"] = struct.unpack_from("<I", b, r)[0]
        elif t == 27:
            st["pos"] = struct.unpack_from("<2i", b, r)
        elif t == 54:
            p = struct.unpack_from("<2i", b, r)
            line(st["pos"], p)
            st["pos"] = p
        elif t in (4, 6, 87, 89, 3, 86):                   # POLYLINE(16) / POLYLINETO(16) / POLYGON(16)
            n = struct.unpack_from("<I", b, r + 16)[0]
            fmt, step = ("<2h", 4) if t in (87, 89, 86) else ("<2i", 8)
            pts = [struct.unpack_from(fmt, b, r + 20 + i * step) for i in range(n)]
            if t in (6, 89):
                pts = [st["pos"]] + pts
            if t in (3, 86) and pts:
                pts = pts + [pts[0]]
            for p0, p1 in zip(pts, pts[1:]):
                line(p0, p1)
            if t in (6, 89) and pts:
                st["pos"] = pts[-1]
        elif t in (7, 90, 8, 91):                          # POLYPOLYLINE(16) / POLYPOLYGON(16)
            npoly, total = struct.unpack_from("<II", b, r + 16)
            counts = struct.unpack_from(f"<{npoly}I", b, r + 24)
            fmt, step = ("<2h", 4) if t in (90, 91) else ("<2i", 8)
            base = r + 24 + 4 * npoly
            k = 0
            for c in counts:
                pts = [struct.unpack_from(fmt, b, base + (k + i) * step) for i in range(c)]
                if t in (8, 91) and pts:
                    pts = pts + [pts[0]]
                for p0, p1 in zip(pts, pts[1:]):
                    line(p0, p1)
                k += c
        elif t == 84:                                      # EXTTEXTOUTW
            ex = r + 16 + 12
            rx, ry, nch, offs = struct.unpack_from("<2iII", b, ex)
            s = b[off + offs: off + offs + 2 * nch].decode("utf-16-le", "ignore")
            f = st["font"]
            if f and s.strip():
                sxm, sym = scale_mm()
                em_mm = abs(f[1]) * sym if f[1] < 0 else abs(f[1]) * sym / 1.117   # cell -> em (Arial)
                x, y = to_mm(rx, ry)
                d.texts.append((x, y, s, em_mm / MM_PER_PT, f[2] / 10.0, f[3], f[4], st["align"]))
        off += size
    return d


# ---------------------------------------------------------------- WMF
def parse_wmf(b: bytes, page_hint: tuple[float, float] | None = None) -> Drawing:
    """`page_hint`: picture size in mm (oleObj imgW/imgH) for WMFs without a placeable header, whose
    logical window (SETWINDOWEXT) is then mapped onto that size."""
    off = 0
    inch = 1440
    bbox = None
    if struct.unpack_from("<I", b, 0)[0] == 0x9AC6CDD7:    # placeable header
        bbox = struct.unpack_from("<4h", b, 6)
        inch = struct.unpack_from("<H", b, 14)[0]
        off = 22
    hdr_words = struct.unpack_from("<H", b, off + 2)[0]
    off += hdr_words * 2
    mm_per_unit = 25.4 / inch
    if bbox:
        x0, y0 = bbox[0], bbox[1]
        page = ((bbox[2] - bbox[0]) * mm_per_unit, (bbox[3] - bbox[1]) * mm_per_unit)
    else:
        x0 = y0 = 0
        page = (0.0, 0.0)
    d = Drawing(page)
    st = dict(worg=(0, 0), wext=None, pen=0.0, color=0, font=None, pos=(0, 0), align=0)
    objs: dict[int, tuple] = {}
    stack = []

    def free_slot():
        i = 0
        while i in objs:
            i += 1
        return i

    if not bbox and page_hint:
        d.page_mm = page_hint

    def to_mm(x, y):
        # placeable WMF: logical units == bbox units unless a window ext rescales them onto the bbox
        if st["wext"] and bbox:
            sx = (bbox[2] - bbox[0]) / st["wext"][0]
            sy = (bbox[3] - bbox[1]) / st["wext"][1]
            return (x - st["worg"][0]) * sx * mm_per_unit, (y - st["worg"][1]) * sy * mm_per_unit
        if st["wext"] and page_hint:
            return ((x - st["worg"][0]) * page_hint[0] / st["wext"][0],
                    (y - st["worg"][1]) * page_hint[1] / st["wext"][1])
        return (x - x0) * mm_per_unit, (y - y0) * mm_per_unit

    def unit_mm():
        if st["wext"] and bbox:
            return abs((bbox[3] - bbox[1]) / st["wext"][1]) * mm_per_unit
        if st["wext"] and page_hint:
            return abs(page_hint[1] / st["wext"][1])
        return mm_per_unit

    while off + 6 <= len(b):
        size, fn = struct.unpack_from("<IH", b, off)
        if size < 3:
            break
        r = off + 6
        if fn == 0x0000:
            break
        elif fn == 0x020B:                                 # SETWINDOWORG (y, x)
            y, x = struct.unpack_from("<2h", b, r)
            st["worg"] = (x, y)
        elif fn == 0x020C:                                 # SETWINDOWEXT (y, x)
            y, x = struct.unpack_from("<2h", b, r)
            st["wext"] = (x, y)
        elif fn == 0x001E:
            stack.append(dict(st))
        elif fn == 0x0127:
            if stack:
                st.update(stack.pop())
        elif fn == 0x02FA:                                 # CREATEPENINDIRECT
            style, wx, wy = struct.unpack_from("<Hhh", b, r)
            col = struct.unpack_from("<I", b, r + 6)[0]
            objs[free_slot()] = ("pen", wx, col)
        elif fn == 0x02FB:                                 # CREATEFONTINDIRECT
            h, w, esc, ori, weight = struct.unpack_from("<5h", b, r)
            face = b[r + 18: r + 18 + 32].split(b"\x00")[0].decode("latin-1", "ignore")
            objs[free_slot()] = ("font", h, esc, weight, face)
        elif fn in (0x02FC, 0x0142, 0x06FF, 0x00F7, 0x0626):   # brush / dib brush / region / palette ...
            objs[free_slot()] = ("other",)
        elif fn == 0x012D:                                 # SELECTOBJECT
            o = objs.get(struct.unpack_from("<H", b, r)[0])
            if o and o[0] == "pen":
                st["pen"], st["color"] = abs(o[1]) * unit_mm(), o[2]
            elif o and o[0] == "font":
                st["font"] = o
        elif fn == 0x01F0:                                 # DELETEOBJECT
            objs.pop(struct.unpack_from("<H", b, r)[0], None)
        elif fn == 0x012E:
            st["align"] = struct.unpack_from("<H", b, r)[0]
        elif fn == 0x0214:                                 # MOVETO (y, x)
            y, x = struct.unpack_from("<2h", b, r)
            st["pos"] = (x, y)
        elif fn == 0x0213:                                 # LINETO
            y, x = struct.unpack_from("<2h", b, r)
            a, c = to_mm(*st["pos"]), to_mm(x, y)
            d.segs.append((a[0], a[1], c[0], c[1], st["pen"], st["color"]))
            st["pos"] = (x, y)
        elif fn in (0x0325, 0x0324):                       # POLYLINE / POLYGON
            n = struct.unpack_from("<h", b, r)[0]
            pts = [struct.unpack_from("<2h", b, r + 2 + 4 * i) for i in range(n)]
            if fn == 0x0324 and pts:
                pts.append(pts[0])
            for p0, p1 in zip(pts, pts[1:]):
                a, c = to_mm(*p0), to_mm(*p1)
                d.segs.append((a[0], a[1], c[0], c[1], st["pen"], st["color"]))
        elif fn == 0x0538:                                 # POLYPOLYGON
            npoly = struct.unpack_from("<H", b, r)[0]
            counts = struct.unpack_from(f"<{npoly}H", b, r + 2)
            k = r + 2 + 2 * npoly
            for c in counts:
                pts = [struct.unpack_from("<2h", b, k + 4 * i) for i in range(c)]
                k += 4 * c
                for p0, p1 in zip(pts + pts[:1], pts[1:] + pts[:1]):
                    a, e = to_mm(*p0), to_mm(*p1)
                    d.segs.append((a[0], a[1], e[0], e[1], st["pen"], st["color"]))
        elif fn in (0x0a32, 0x0521):                       # EXTTEXTOUT / TEXTOUT
            if fn == 0x0a32:
                y, x, n, opts = struct.unpack_from("<hhhH", b, r)
                k = r + 8 + (8 if opts & 0x0006 else 0)
                s = b[k:k + n]
            else:
                n = struct.unpack_from("<h", b, r)[0]
                s = b[r + 2:r + 2 + n]
                k = r + 2 + n + (n & 1)
                y, x = struct.unpack_from("<2h", b, k)
            f = st["font"]
            txt = s.decode("cp1252", "ignore")
            if f and txt.strip():
                em_mm = abs(f[1]) * unit_mm() if f[1] < 0 else abs(f[1]) * unit_mm() / 1.117
                px, py = to_mm(x, y)
                d.texts.append((px, py, txt, em_mm / MM_PER_PT, f[2] / 10.0, f[3], f[4], st["align"]))
        off += size * 2
    if not bbox and not page_hint and d.segs:
        xs = [v for s in d.segs for v in (s[0], s[2])]
        ys = [v for s in d.segs for v in (s[1], s[3])]
        d.page_mm = (max(xs), max(ys))
    return d


# ---------------------------------------------------------------- frames, ticks, fonts
def _merge(lines, axis_tol=0.08, gap=0.3):
    """Join collinear touching segments: [(c, lo, hi, w)] grouped by c."""
    lines = sorted(lines)
    out = []
    for c, lo, hi, w in lines:
        if out and abs(out[-1][0] - c) < axis_tol and lo <= out[-1][2] + gap:
            pc, plo, phi, pw = out[-1]
            out[-1] = (pc, plo, max(phi, hi), max(pw, w))
        else:
            out.append((c, lo, hi, w))
    return out


def find_frames(d: Drawing, min_frac=0.18):
    """Axis-aligned rectangles made of long lines (Origin layer frames). Returns list of dicts in mm."""
    W, H = d.page_mm
    hs, vs = [], []
    for x0, y0, x1, y1, w, col in d.segs:
        if abs(y1 - y0) < 0.05 and abs(x1 - x0) > 0.2:
            hs.append((round((y0 + y1) / 2, 2), min(x0, x1), max(x0, x1), w))
        elif abs(x1 - x0) < 0.05 and abs(y1 - y0) > 0.2:
            vs.append((round((x0 + x1) / 2, 2), min(y0, y1), max(y0, y1), w))
    H_ = [h for h in _merge(hs) if h[2] - h[1] >= min_frac * W]
    V_ = [v for v in _merge(vs) if v[2] - v[1] >= min_frac * H]
    frames = []
    for i, (yb, xl, xr, wb) in enumerate(H_):             # bottom candidates
        for yt, xl2, xr2, wt in H_:
            if yt >= yb - 5 or abs(xl - xl2) > 0.4 or abs(xr - xr2) > 0.4:
                continue
            left = [v for v in V_ if abs(v[0] - xl) < 0.4 and v[1] <= yt + 0.4 and v[2] >= yb - 0.4]
            right = [v for v in V_ if abs(v[0] - xr) < 0.4 and v[1] <= yt + 0.4 and v[2] >= yb - 0.4]
            if left and right:
                frames.append(dict(left=xl, top=yt, w=xr - xl, h=yb - yt,
                                   line_pt=max(wb, wt, left[0][3], right[0][3]) / MM_PER_PT, open=False))
    if not frames:                                          # open frame: bottom + left axis only
        for yb, xl, xr, wb in H_:
            left = [v for v in V_ if abs(v[0] - xl) < 0.4 and abs(v[2] - yb) < 0.4]
            if left:
                v = max(left, key=lambda v: v[2] - v[1])
                frames.append(dict(left=xl, top=v[1], w=xr - xl, h=yb - v[1],
                                   line_pt=max(wb, v[3]) / MM_PER_PT, open=True))
    # drop duplicates and rectangles that contain another frame's edges (legend boxes are small anyway)
    uniq = []
    for f in sorted(frames, key=lambda f: -f["w"] * f["h"]):
        if not any(abs(f["left"] - u["left"]) < 0.5 and abs(f["top"] - u["top"]) < 0.5 and
                   abs(f["w"] - u["w"]) < 0.5 and abs(f["h"] - u["h"]) < 0.5 for u in uniq):
            uniq.append(f)
    return uniq


def ticks_on(d: Drawing, f: dict):
    """Short perpendicular segments touching the bottom / left frame edges -> lengths (mm) and direction."""
    xb, yb, xl = f["top"] + f["h"], f["top"] + f["h"], f["left"]
    out = {"bottom_in": [], "bottom_out": [], "left_in": [], "left_out": [], "width": []}
    for x0, y0, x1, y1, w, col in d.segs:
        if abs(x1 - x0) < 0.05 and 0.3 < abs(y1 - y0) < 0.25 * f["h"] and f["left"] - 0.1 <= x0 <= f["left"] + f["w"] + 0.1:
            lo, hi = min(y0, y1), max(y0, y1)
            if abs(hi - yb) < 0.15:
                out["bottom_in"].append(hi - lo); out["width"].append(w)
            elif abs(lo - yb) < 0.15:
                out["bottom_out"].append(hi - lo); out["width"].append(w)
        if abs(y1 - y0) < 0.05 and 0.3 < abs(x1 - x0) < 0.25 * f["w"] and f["top"] - 0.1 <= y0 <= yb + 0.1:
            lo, hi = min(x0, x1), max(x0, x1)
            if abs(lo - xl) < 0.15:
                out["left_in"].append(hi - lo); out["width"].append(w)
            elif abs(hi - xl) < 0.15:
                out["left_out"].append(hi - lo); out["width"].append(w)
    return out


def text_roles(d: Drawing, f: dict):
    """Tick labels: numeric texts just below the bottom edge / left of the left edge. Titles: the rest near axes."""
    bot, left = f["top"] + f["h"], f["left"]
    num = re.compile(r"^[\s\-−+]?[\d.,]+([eE][\-+]?\d+)?\s*$")
    tick_b, tick_l, title_x, title_y = [], [], [], []
    for x, y, s, pt, esc, weight, face, align in d.texts:
        inside_x = left - 2 <= x <= left + f["w"] + 2
        inside_y = f["top"] - 2 <= y <= bot + 2
        if abs(esc) > 45:                                   # rotated: y title
            if x < left and inside_y:
                title_y.append((pt, left - x, s, weight, face))
            continue
        isnum = bool(num.match(s)) or s.strip() in ("10",)
        if inside_x and bot - 1 < y < bot + 12 and isnum:
            tick_b.append((pt, y - bot, s, weight, face))
        elif inside_y and x < left and isnum:
            tick_l.append((pt, left - x, s, weight, face))
        elif inside_x and y > bot and not isnum:
            title_x.append((pt, y - bot, s, weight, face))
    return tick_b, tick_l, title_x, title_y


def _mode(vals, nd=1):
    if not vals:
        return None
    from collections import Counter
    c = Counter(round(v, nd) for v in vals)
    return c.most_common(1)[0][0]


def analyze(d: Drawing) -> list[dict]:
    """Layer frames = rectangles with ticks and tick labels on an edge; grid cells, legend boxes, bars and
    rectangles inside another labelled frame are dropped."""
    rows = []
    kept = []
    for f in find_frames(d):
        t = ticks_on(d, f)
        tb, tl, tx, ty = text_roles(d, f)
        n_ticks = len(t["bottom_in"] + t["bottom_out"] + t["left_in"] + t["left_out"])
        if len(tb) + len(tl) < 3:          # some previews carry no tick marks (hidden or tick length 0)
            continue
        if any(k["left"] - 0.3 <= f["left"] and f["left"] + f["w"] <= k["left"] + k["w"] + 0.3 and
               k["top"] - 0.3 <= f["top"] and f["top"] + f["h"] <= k["top"] + k["h"] + 0.3 for k in kept):
            continue
        kept.append(f)
        maj_in = max(t["bottom_in"] + t["left_in"], default=0)
        maj_out = max(t["bottom_out"] + t["left_out"], default=0)
        rows.append(dict(
            frame_left_mm=round(f["left"], 2), frame_top_mm=round(f["top"], 2),
            frame_w_mm=round(f["w"], 2), frame_h_mm=round(f["h"], 2), open_frame=f["open"],
            frame_line_pt=round(f["line_pt"], 2),
            tick_dir="in" if maj_in >= maj_out and maj_in else ("out" if maj_out else ""),
            major_tick_pt=round(max(maj_in, maj_out) / MM_PER_PT, 2),
            minor_tick_pt=round(_minor(t) / MM_PER_PT, 2),
            tick_label_pt=_mode([p for p, *_ in tb + tl]),
            axis_title_pt=_mode([p for p, *_ in tx + ty]),
            x_title=(tx[0][2] if tx else ""), y_title=(ty[0][2] if ty else ""),
            font=(_mode_str([fc for *_, fc in tb + tl + tx + ty])),
            bold=_mode([1.0 if w >= 600 else 0.0 for _, _, _, w, _ in tb + tl + tx + ty], 0),
            x_title_gap_mm=_mode([g for _, g, *_ in tx], 2), y_title_gap_mm=_mode([g for _, g, *_ in ty], 2),
            n_tick_labels=len(tb) + len(tl), n_ticks=n_ticks,
            right_labels=sum(1 for x, y, s_, *_ in d.texts if x > f["left"] + f["w"] + 0.3 and
                             f["top"] - 1 <= y <= f["top"] + f["h"] + 1 and re.match(r"^[\s\-\u2212+]?[\d.,]+\s*$", s_)),
            legend_pt=_mode([pt for x, y, s_, pt, esc, *_ in d.texts if f["left"] < x < f["left"] + f["w"] and
                             f["top"] < y < f["top"] + f["h"] and abs(esc) < 45 and re.search("[A-Za-z]", s_)]),
        ))
    return rows


def _minor(t):
    v = sorted(t["bottom_in"] + t["left_in"] + t["bottom_out"] + t["left_out"])
    if len(v) < 2:
        return 0.0
    big = v[-1]
    small = [x for x in v if x < 0.8 * big]
    return max(small) if small else 0.0


def _mode_str(vals):
    from collections import Counter
    return Counter(vals).most_common(1)[0][0] if vals else ""


# ---------------------------------------------------------------- PPT extraction
def graphs_in(pptx: Path):
    from pptx import Presentation
    prs = Presentation(str(pptx))
    for si, slide in enumerate(prs.slides, start=1):
        def walk(shapes, dx=0, dy=0, sx=1.0, sy=1.0):
            for sh in shapes:
                if sh.shape_type == 6:                      # group: child coordinates are rescaled
                    g = sh._element
                    off = g.find(".//a:chOff", NS)
                    ext = g.find(".//a:chExt", NS)
                    if off is not None and ext is not None and int(ext.get("cx")) and int(ext.get("cy")):
                        gsx = sh.width / int(ext.get("cx"))
                        gsy = sh.height / int(ext.get("cy"))
                        gdx = sh.left - int(off.get("x")) * gsx
                        gdy = sh.top - int(off.get("y")) * gsy
                        yield from walk(sh.shapes, dx + gdx * sx, dy + gdy * sy, sx * gsx, sy * gsy)
                    else:
                        yield from walk(sh.shapes, dx, dy, sx, sy)
                    continue
                if sh.shape_type != 7:
                    continue
                prog = sh.ole_format.prog_id or ""
                if not prog.startswith("Origin"):
                    continue
                el = sh._element
                obj = el.find(".//p:oleObj", NS)
                blip = el.find(".//a:blip", NS)
                part = slide.part.related_part(blip.get(f"{{{NS['r']}}}embed")) if blip is not None else None
                yield dict(pptx=pptx.name, slide=si, shape=sh.name, prog=prog,
                           x_mm=(dx + sh.left * sx) / 36000, y_mm=(dy + sh.top * sy) / 36000,
                           w_mm=sh.width * sx / 36000, h_mm=sh.height * sy / 36000,
                           img_w_mm=int(obj.get("imgW", 0)) / 36000 if obj is not None else 0,
                           img_h_mm=int(obj.get("imgH", 0)) / 36000 if obj is not None else 0,
                           preview=part.blob if part is not None else b"",
                           preview_type=part.content_type if part is not None else "")
        yield from walk(slide.shapes)


def main(argv):
    files = [Path(a) for a in argv] or sorted((PRIV / "FigureSet").glob("*.pptx"))
    (OUT / "previews").mkdir(parents=True, exist_ok=True)
    rows = []
    for p in files:
        for k, g in enumerate(graphs_in(p)):
            ext = "emf" if "emf" in g["preview_type"] else ("wmf" if "wmf" in g["preview_type"] else "bin")
            gid = f"{p.stem[:24].replace(' ', '_')}_s{g['slide']:02d}_{k:03d}"
            blob = g.pop("preview")
            (OUT / "previews" / f"{gid}.{ext}").write_bytes(blob)
            base = dict(id=gid, **{k2: (round(v, 2) if isinstance(v, float) else v) for k2, v in g.items()})
            try:
                hint = (g["img_w_mm"], g["img_h_mm"]) if g["img_w_mm"] else (g["w_mm"], g["h_mm"])
                d = parse_emf(blob) if ext == "emf" else parse_wmf(blob, hint)
                base.update(page_w_mm=round(d.page_mm[0], 2), page_h_mm=round(d.page_mm[1], 2),
                            scale=round(g["w_mm"] / d.page_mm[0], 3) if d.page_mm[0] else None,
                            n_segs=len(d.segs), n_texts=len(d.texts))
                layers = analyze(d)
            except Exception as e:   # one bad preview must not stop the survey
                base.update(error=f"{type(e).__name__}: {e}"[:120])
                layers = []
            if not layers:
                rows.append(base | {"layer": 0})
            for li, lay in enumerate(layers, start=1):
                rows.append(base | {"layer": li} | lay)
    keys = []
    for r in rows:
        for k2 in r:
            if k2 not in keys:
                keys.append(k2)
    with open(OUT / "origin_graphs.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows -> {OUT / 'origin_graphs.csv'}")


if __name__ == "__main__":
    main(sys.argv[1:])
