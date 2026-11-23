"""Presets applied to a data set (graph module): which columns are plotted and how the curves look.

Everything here works on format 1 column descriptions (formats/dataset.py ColumnInfo), so a preset works with
any importer that fills in the vocabulary words. The window (gui/session.py) and batch export call these.
"""
from __future__ import annotations

import re
from typing import Callable

from ..formats.dataset import ColumnInfo
from . import theme
from .preset import SERIES_STYLE_KEYS, ColumnPick, Preset, StyleRule
from .spec import Series


# ---------------------------------------------------------------- one look, used everywhere
def leakage_look(s: Series, color: str) -> Series:
    """F-017 (PI): a secondary curve (FET gate leakage I_G) is a dashed line without symbols in the colour of
    its run's main curve. The automatic recipe and every preset use this one definition."""
    return s.model_copy(update={"kind": "line", "color": color, "marker": "none", "line_style": "dash"})


def rainbow(i: int, n: int) -> str:
    """Colour i of n from violet to red (matplotlib 'rainbow', ends trimmed so both stay readable)."""
    import matplotlib
    import matplotlib.colors as mc
    t = 0.0 if n <= 1 else i / (n - 1)
    return mc.to_hex(matplotlib.colormaps["rainbow"](0.02 + 0.96 * t))


# ---------------------------------------------------------------- columns
def pick_columns(pick: ColumnPick, columns: list[ColumnInfo], quantity_of: Callable[[str], str],
                 exclude: set, usable: Callable[[ColumnInfo], bool]) -> list[ColumnInfo]:
    """Columns matching a preset's axis choice, best X candidates first. A terminal is a preference: when no
    column has it, every column of the quantity counts (files without terminal names still work)."""
    cands = [c for c in columns if quantity_of(c.name) == pick.quantity and c.name not in exclude and usable(c)]
    terms = pick.terminals()
    if terms:
        with_term = [c for c in cands if c.terminal in terms]
        if with_term:
            cands = sorted(with_term, key=lambda c: terms.index(c.terminal))
    # sweep-like columns make the best X; step columns (few values) are series parameters (stable sort)
    cands.sort(key=lambda c: (c.features.get("blocks", False),
                              not (c.features.get("sweep") or c.features.get("monotonic")
                                   or c.features.get("repeating"))))
    return cands


def pick_roles(p: Preset, columns: list[ColumnInfo], roles: dict[str, str],
               quantity_of: Callable[[str], str]) -> dict[str, str]:
    """New roles (column -> x / y / y2 / group / none ...) after applying the preset's column choice."""
    roles = dict(roles)

    def usable(c):
        return c.role not in ("constant", "flag") and roles.get(c.name) != "yerr"

    x_now = next((k for k, v in roles.items() if v == "x"), None)
    if p.x and (x_now is None or quantity_of(x_now) != p.x.quantity or
                (p.x.terminals() and next(c for c in columns if c.name == x_now).terminal not in p.x.terminals())):
        c = pick_columns(p.x, columns, quantity_of, set(), usable)
        if c and c[0].name != x_now:
            for k, v in list(roles.items()):
                if v == "x":
                    roles[k] = "none"
            roles[c[0].name] = "x"
    x_now = next((k for k, v in roles.items() if v == "x"), None)
    group = next((k for k, v in roles.items() if v == "group"), None)
    if p.y:
        ys = [c.name for c in pick_columns(p.y, columns, quantity_of, {x_now, group}, usable)]
        if ys:
            for k, v in list(roles.items()):
                if v in ("y", "y2"):
                    roles[k] = "none"
            for y in ys:
                roles[y] = "y"
    if p.y2:
        for c in pick_columns(p.y2, columns, quantity_of, {x_now, group}, usable):
            if roles.get(c.name) == "none":
                roles[c.name] = "y2"
    return roles


# ---------------------------------------------------------------- looks
def _where_key(s: Series) -> tuple:
    return tuple((c.col, c.op, str(c.value)) for c in s.where)


def _matches(rule: StyleRule, s: Series, col: ColumnInfo | None) -> bool:
    w = rule.when
    for key, want in w.items():
        wants = want if isinstance(want, list) else [want]
        if key == "column":
            if not any(re.search(str(x), s.y) for x in wants):
                return False
        elif key == "axis":
            if s.axis not in wants:
                return False
        elif col is None:
            return False
        elif key == "secondary":
            if bool(col.features.get("secondary")) not in [bool(x) for x in wants]:
                return False
        elif getattr(col, key, None) not in wants:
            return False
    return True


def style_series(series: list[Series], p: Preset | None, columns: list[ColumnInfo]) -> list[Series]:
    """The preset's looks on the curves the automatic recipe made: kind, palette, per-curve styles, then the
    rules by meaning. Secondary curves keep the leakage look in the colour of their run."""
    if p is None:
        return series
    info = {c.name: c for c in columns or []}
    secondary = {n for n, c in info.items() if c.features.get("secondary")}
    n = len([s for s in series if s.y not in secondary])
    out: list[Series] = []
    first_color: dict[tuple, str] = {}           # run (where) -> colour of its first main curve
    i = -1
    last_color = None
    for s in series:
        if s.y in secondary:
            out.append(leakage_look(s, first_color.get(_where_key(s)) or last_color or s.color))
            continue
        i += 1
        upd: dict = {}
        if p.kind:
            upd["kind"] = p.kind
        if p.palette == "origin":
            upd.update(color=theme.ORIGIN_COLORS[i % 10], marker=theme.MARKER_CYCLE[i % 10])
        elif p.palette == "gradient" and n > 1:
            g = theme.LAB_GRADIENT
            upd["color"] = g[round(i * (len(g) - 1) / (n - 1))]
        elif p.palette == "reds":
            upd["color"] = theme.REDS3[i % 3]
        elif p.palette == "single":
            upd["color"] = p.single_color
        elif p.palette == "rainbow":          # O-004: Origin's rainbow, violet (first) to red (last)
            upd["color"] = rainbow(i, n)
        elif p.palette == "grey_highlight":   # O-004: many cycles in grey, the last one in red
            upd["color"] = theme.HIGHLIGHT if i == n - 1 else theme.GREY
        if p.series_styles:
            upd.update({k: v for k, v in p.series_styles[i % len(p.series_styles)].items()
                        if k in SERIES_STYLE_KEYS})
        s2 = s.model_copy(update=upd)
        last_color = s2.color
        first_color.setdefault(_where_key(s2), s2.color)
        out.append(s2)
    if p.styles:
        styled = []
        for s in out:
            for rule in p.styles:
                if _matches(rule, s, info.get(s.y)):
                    upd = dict(rule.set)
                    if upd.get("color") == "group":
                        upd["color"] = first_color.get(_where_key(s), s.color)
                    s = s.model_copy(update=upd)
            styled.append(s)
        out = styled
    return out
