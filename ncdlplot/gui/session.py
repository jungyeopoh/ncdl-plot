"""GUI state without Qt: file -> detected columns -> user corrections -> spec -> render.

The window only calls these methods, so every GUI action can be tested headless.
User choices are stored as overrides on top of the automatic spec, so changing a column role
re-runs detection without losing colours, axis settings or the figure size.
"""
from __future__ import annotations

import copy
import io
import json
import re
from pathlib import Path

from ..core import preset as presets
from ..core import recipe
from ..core.auto import READ_NUMBER, assign_roles, read_number_ys, stack_offsets
from ..core.preset import ColumnPick, Preset
from ..core.renderer import RenderResult, auto_entries, pick_entries
from ..core.spec import Arrow, Axis, FigureSpec, FrameStyle, Legend, RefLine, Series, Shade, Size, Text
from ..export.save import save
from ..formats.dataset import ColumnInfo
from ..formats.vocabulary import QUANTITIES
from ..io.columns import analyze, is_matrix
from ..io.formulas import apply_formulas
from ..io.importers import read_table
from ..pipeline import auto_spec, matrix_spec, render

ROLES = ["x", "y", "y2", "group", "yerr", "none"]
ROLE_LABELS = {"x": "X", "y": "Y", "y2": "Y (right)", "group": "Series by", "yerr": "Y error (±)", "none": "—"}
QUANTITY_LABELS = {k: k.capitalize() for k in QUANTITIES} | {"category": "Category (names)"}
ROW_COLUMN = "Row number"   # X when no column is chosen as X (box per column, values in file order)
ANNOTATION_KEYS = ("texts", "ref_lines", "shades", "arrows")


def empty_annotations() -> dict:
    return {k: [] for k in ANNOTATION_KEYS}


LEGEND_KEYS = ("loc", "frame", "pos_mm", "fill", "frame_color", "frame_width", "ncol", "title")  # legend settings the window and presets keep
# O-026: the legend dict may also hold "hide" and "order" (lists of entry labels)
AXIS_KEYS = ("title", "scale", "range", "major", "minor", "reverse", "decimals", "color", "absolute",
             "title_offset_mm", "format", "tick_labels",
             "first_major", "tick_dir", "opposite", "label_rotation", "label_size", "grid", "ticks", "tick_texts",
             "label_bold", "title_size", "title_bold")
SERIES_KEYS = ("visible", "kind", "color", "marker", "marker_size", "marker_edge_width", "marker_fill",
               "line_style", "line_width", "axis", "label", "fit", "fit_range", "fit_text", "stat", "bins",
               "hist_norm", "box_group", "box_points", "marker_edge_color", "connect", "yerr", "yerr_minus", "xerr",
               "error_style", "error_cap")
TEMPLATE_DIR = Path.home() / ".ncdlplot" / "templates"


def series_key(s: Series) -> str:
    """Stable id of a plotted series across rebuilds: Y column (+ group value)."""
    if not s.where:
        return s.y
    v = s.where[0].value
    return s.y + (f"|{v}" if isinstance(v, str) else f"|{v:g}")


class Session:
    def __init__(self):
        self.path: Path | None = None
        self.sheet = None
        self.df = None
        self.columns: list[ColumnInfo] = []
        self.formulas: dict[str, str] = {}
        self.roles: dict[str, str] = {}
        self.quantities: dict[str, str] = {}
        self.axis: dict[str, dict] = {"x": {}, "y": {}, "y2": {}}
        self.series_style: dict[str, dict] = {}
        self.heatmap = False
        self.stack: bool | None = None       # B-013: None = automatic (spectra stacked), True / False forced
        self.heatmap_norm = "none"           # B-019: none | row | all
        self.heatmap_opts: dict = {}         # O-004: cmap, values, colorbar, colorbar_title; force = any table
        self.palette: str | None = None      # O-004: window colour set (auto, origin, rainbow, grey_highlight ...)
        self.legend: dict = {}               # visible + LEGEND_KEYS + hide / order (O-026)
        self.legend_labels: list[str] = []   # O-026: every automatic legend entry of the last build, in file order
        self.kind: str | None = None          # None = automatic (applies to all series)
        self.size = Size()
        self.frame: dict = {}                 # FrameStyle overrides
        self.spec: FigureSpec | None = None
        self.result: RenderResult | None = None
        self.preset: Preset | None = None
        self.fixed: FigureSpec | None = None   # a saved figure being re-edited (B-026)
        self.annotations: dict = empty_annotations()   # O-003: texts, reference lines, shades, arrows
        self.read_number = False             # F-032: no X column -> X is "Read number" (else "Row number")

    # ------------------------------------------------------------ data
    def load(self, path, sheet=None) -> None:
        self.path, self.sheet = Path(path).resolve(), sheet   # absolute: saved figures re-open from anywhere
        self.formulas = {}
        self.df = read_table(self.path, sheet)
        self.columns = assign_roles(analyze(self.df))
        self.roles = {c.name: (c.role if c.role in ROLES else "none") for c in self.columns}
        for c in self.columns:      # B-035: std / error columns show as "Y error"; set "—" to drop the bars
            if c.features.get("error") and self.roles[c.name] == "none":
                self.roles[c.name] = "yerr"
        self.heatmap = is_matrix(self.df)      # B-019: confusion-matrix tables open as a heatmap
        # F-032: readings with no X column (RTN) are plotted against the read number, not the row number
        self.read_number = bool(read_number_ys(self.columns, "matrix" if self.heatmap else "columns"))
        self.stack = None
        self.heatmap_norm = "none"
        self.heatmap_opts = {}
        self.palette = None
        self.quantities = {}
        self.axis = {"x": {}, "y": {}, "y2": {}}
        self.series_style = {}
        self.legend = {}
        self.kind = None
        self.spec = None
        self.fixed = None
        self.annotations = empty_annotations()
        if self.preset is not None:
            self.apply_preset(self.preset)

    # ------------------------------------------------------------ saved figures (B-026)
    def load_figure(self, json_path) -> None:
        """Re-open a figure saved as .json: same data, same look, editable again. Texts, shades and
        reference lines from the file are kept until you change which columns are plotted."""
        json_path = Path(json_path)
        spec = FigureSpec.load(json_path)
        key = spec.series[0].data if spec.series else next(iter(spec.data))
        src = spec.data[key]
        p = Path(src.path)
        p = p if p.is_absolute() else (json_path.parent / p).resolve()
        keep = self.preset
        self.preset = None
        self.load(p, src.sheet)
        self.preset = keep
        if src.formulas:
            self.set_formulas(dict(src.formulas))
        cols = {c.name for c in self.columns}
        self.roles = {c: "none" for c in cols}
        for s in spec.series:
            if s.data != key:
                continue
            self.roles[s.x] = "x"
            if s.y in cols:
                self.roles[s.y] = "y2" if s.axis == "right" else "y"
            if s.where and s.where[0].col in cols:
                self.roles[s.where[0].col] = "group"
        default = FigureSpec().x
        for which in ("x", "y", "y2"):
            a = getattr(spec, which)
            self.axis[which] = {} if a is None else {k: getattr(a, k) for k in AXIS_KEYS
                                                     if getattr(a, k) != getattr(default, k)}
            if a is not None and a.title:
                self.axis[which]["title_user"] = True
        self.series_style = {series_key(s): {k: getattr(s, k) for k in SERIES_KEYS} for s in spec.series}
        self.legend = {} if spec.legends else {"visible": False}
        if spec.legends and spec.legends[0].entries != "auto":    # O-026: entries picked in the window
            spec = self._entries_to_state(spec)
        self.frame = spec.frame.model_dump(exclude_defaults=True)
        self.size = spec.size
        data = {}
        for k, d in spec.data.items():
            q = Path(d.path)
            data[k] = d.model_copy(update={"path": str(q if q.is_absolute() else (json_path.parent / q).resolve())})
        self.fixed = spec.model_copy(update={"data": data})
        self.annotations = {k: [x.model_dump(mode="json") for x in getattr(spec, k)] for k in ANNOTATION_KEYS}

    def _build_fixed(self) -> FigureSpec:
        spec = self.fixed.model_copy(deep=True)
        spec.series = [s.model_copy(update={k: v for k, v in self.series_style.get(series_key(s), {}).items()
                                            if k in SERIES_KEYS}) for s in spec.series]
        for which in ("x", "y", "y2"):
            cur = getattr(spec, which)
            upd = {k: v for k, v in self.axis[which].items() if k in AXIS_KEYS}
            if cur is None and upd and any(s.axis == "right" for s in spec.series):
                cur = Axis()
            if cur is not None:
                setattr(spec, which, cur.model_copy(update=upd))
        if self.legend:  # keep the file's legend entries; only show/hide, position and frame change
            if not self.legend.get("visible", True):
                spec.legends = []
            else:
                first = spec.legends[0] if spec.legends else Legend()
                upd = {k: self.legend[k] for k in LEGEND_KEYS if k in self.legend}
                spec.legends = [first.model_copy(update=upd)] + spec.legends[1:]
        self._apply_legend_entries(spec)
        spec.frame = FrameStyle(**self.frame)
        spec.size = self.size
        self._apply_annotations(spec)
        return FigureSpec.model_validate(spec.model_dump())

    def _apply_annotations(self, spec: FigureSpec) -> None:
        """O-003: the window's annotations replace those of the spec (a re-opened figure starts with its own)."""
        spec.texts = [Text(**d) for d in self.annotations.get("texts", [])]
        spec.ref_lines = [RefLine(**d) for d in self.annotations.get("ref_lines", [])]
        spec.shades = [Shade(**d) for d in self.annotations.get("shades", [])]
        spec.arrows = [Arrow(**d) for d in self.annotations.get("arrows", [])]

    # ------------------------------------------------------------ legend entries (O-026)
    def _apply_legend_entries(self, spec: FigureSpec) -> None:
        """Hide / reorder the automatic legend entries of the first legend (stale labels are ignored)."""
        L = spec.legends[0] if spec.legends else None
        base = auto_entries(spec) if L is not None and L.entries == "auto" else []
        self.legend_labels = [e.label for e in base]
        hide, order = self.legend.get("hide") or [], self.legend.get("order") or []
        stacked = any(s.visible and s.y_offset for s in spec.series)   # stacked curves carry no legend
        if base and (hide or order) and not stacked:
            spec.legends = [L.model_copy(update={"entries": pick_entries(base, hide, order)})] + spec.legends[1:]

    def _entries_to_state(self, spec: FigureSpec) -> FigureSpec:
        """A re-opened figure whose legend lists automatic entries, some hidden or moved: back to
        automatic entries + hide / order, so the Entries dialog can change them again."""
        L = spec.legends[0]
        auto = {e.label: e for e in auto_entries(spec)}
        if not all(auto.get(e.label) == e for e in L.entries):
            return spec                      # entries written by hand: keep them as they are
        shown = [e.label for e in L.entries]
        self.legend["hide"] = [lab for lab in auto if lab not in shown]
        if shown != [lab for lab in auto if lab in shown]:
            self.legend["order"] = shown
        return spec.model_copy(update={"legends": [L.model_copy(update={"entries": "auto"})] + spec.legends[1:]})

    def legend_entry_states(self) -> list[tuple[str, bool]]:
        """Every automatic legend entry in the order shown, with True when shown (Entries dialog)."""
        hide, order = set(self.legend.get("hide") or []), self.legend.get("order") or []
        rank = {lab: i for i, lab in enumerate(order)}
        labels = sorted(self.legend_labels, key=lambda lab: rank.get(lab, len(rank)))
        return [(lab, lab not in hide) for lab in labels]

    def set_legend_entries(self, states: list[tuple[str, bool]]) -> None:
        """Store the Entries dialog's result: hidden labels, and the order when it differs from the file's."""
        legend = {k: v for k, v in self.legend.items() if k not in ("hide", "order")}
        hide = [lab for lab, on in states if not on]
        order = [lab for lab, _ in states]
        if hide:
            legend["hide"] = hide
        if order != [lab for lab in self.legend_labels if lab in order]:
            legend["order"] = order
        self.legend = legend

    def _structure_changed(self) -> None:
        """Column roles changed: a re-opened figure goes back to automatic building (look is kept)."""
        self.fixed = None

    # ------------------------------------------------------------ undo / redo (B-025)
    STATE = ("roles", "quantities", "axis", "series_style", "legend", "kind", "size", "frame", "preset", "fixed",
             "heatmap", "stack", "heatmap_norm", "annotations", "heatmap_opts", "palette")

    def snapshot(self) -> dict:
        return {k: copy.deepcopy(getattr(self, k)) for k in self.STATE} | {"formulas": dict(self.formulas)}

    def restore(self, snap: dict) -> None:
        if snap.get("formulas", {}) != self.formulas:
            self.set_formulas(snap["formulas"])
        for k in self.STATE:
            setattr(self, k, copy.deepcopy(snap[k]))

    # ------------------------------------------------------------ presets (F-014)
    def apply_preset(self, preset: Preset | None) -> None:
        """Make `preset` the active recipe: column choice by quantity + its axis/frame/size/legend
        settings become the starting overrides (your later edits win). None = automatic again."""
        self.preset = preset
        if preset is None or not self.columns:
            return
        self._roles_from_preset(preset)
        self.axis = {"x": {}, "y": {}, "y2": {}}
        for which, a in preset.axis.items():
            self.axis.setdefault(which, {}).update(a)
        self.frame = dict(preset.frame)
        self.legend = dict(preset.legend)
        if preset.size is not None:
            self.size = preset.size
        self.kind = None
        self.series_style = {}

    def _roles_from_preset(self, p: Preset) -> None:
        self.roles = recipe.pick_roles(p, self.columns, self.roles, self.quantity)

    def preset_from_current(self, name: str, description: str = "") -> Preset:
        """Snapshot of the current figure as a preset (styles kept per series, in order)."""
        spec = self.build()   # always from the latest edits
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        y = next((k for k, v in self.roles.items() if v == "y"), None)
        y2 = next((k for k, v in self.roles.items() if v == "y2"), None)
        styles = [{k: getattr(s, k) for k in presets.SERIES_STYLE_KEYS if getattr(s, k) is not None}
                  for s in spec.series]
        axis = {w: {k: v for k, v in a.items() if k in AXIS_KEYS and k != "title"} for w, a in self.axis.items()}
        def pick(col):
            if not col:
                return None
            c = next((k for k in self.columns if k.name == col), None)
            return ColumnPick(quantity=self.quantity(col), terminal=c.terminal if c is not None else None)

        return Preset(name=name, description=description, x=pick(x), y=pick(y), y2=pick(y2), series_styles=styles,
                      axis={w: a for w, a in axis.items() if a}, legend=dict(self.legend), frame=dict(self.frame),
                      size=self.size)

    def _preset_series(self, series: list[Series]) -> list[Series]:
        out = recipe.style_series(series, self.preset, self.columns)
        if self.palette and self.palette != "auto":   # the window's colour set wins over the preset's
            out = recipe.style_series(out, Preset(name="window colours", palette=self.palette), self.columns)
        return out

    def set_formulas(self, formulas: dict[str, str]) -> None:
        """F-013: replace the formula columns; new ones start unused, removed ones lose their role."""
        raw = read_table(self.path, self.sheet)
        df = apply_formulas(raw, formulas)          # raises ValueError with a readable message
        self.formulas, self.df = dict(formulas), df
        old_roles = dict(self.roles)
        self.columns = analyze(df)
        self.roles = {c.name: old_roles.get(c.name, "none") for c in self.columns}
        for c in self.columns:
            if c.name in formulas:
                c.role = "formula"

    def row_x(self) -> str | None:
        """Name of the X used when no column is X (the row formula), or None when a column is X."""
        if any(v == "x" for v in self.roles.values()):
            return None
        return READ_NUMBER if self.read_number else ROW_COLUMN

    def quantity(self, col: str) -> str:
        return self.quantities.get(col) or next(c.quantity for c in self.columns if c.name == col)

    # ------------------------------------------------------------ corrections (column panel)
    def set_role(self, col: str, role: str) -> None:
        self.heatmap = False        # choosing columns by hand leaves the heatmap view
        self.heatmap_opts.pop("force", None)
        if role == "x":
            was = self.roles.get(col)
            others_y = [k for k, v in self.roles.items() if v == "y" and k != col]
            for k, v in self.roles.items():
                if v == "x" and k != col:
                    # "X is current": the old X takes the vacated Y place (or becomes Y if none is left)
                    self.roles[k] = "y" if (was == "y" or not others_y) else "none"
        if role == "group":
            for k, v in self.roles.items():
                if v == "group":
                    self.roles[k] = "none"
        self.roles[col] = role
        self._drop_auto_titles()
        self._structure_changed()

    def set_quantity(self, col: str, quantity: str) -> None:
        """Known names map to the built-in quantities; anything else is a custom quantity (F-012)."""
        q = quantity.strip()
        known = {k: k for k in QUANTITIES} | {v.lower(): k for k, v in QUANTITY_LABELS.items()}
        self.quantities[col] = known.get(q.lower(), q)
        self._structure_changed()
        self._drop_auto_titles()

    def swap_xy(self) -> None:
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        y = next((k for k, v in self.roles.items() if v == "y"), None)
        if x and y:
            self._structure_changed()
            self.roles[x], self.roles[y] = "y", "x"
            self.axis["x"], self.axis["y"] = self.axis["y"], self.axis["x"]
            self.axis["x"].pop("title", None)
            self.axis["y"].pop("title", None)

    def _drop_auto_titles(self) -> None:
        """Titles follow the columns unless the user typed one."""
        for a in self.axis.values():
            if not a.get("title_user"):
                a.pop("title", None)

    # ------------------------------------------------------------ graph panel
    def set_axis(self, which: str, **kw) -> None:
        for k, v in kw.items():
            if v is None or v == "":
                self.axis[which].pop(k, None)
                if k == "title":
                    self.axis[which].pop("title_user", None)
            else:
                self.axis[which][k] = v
                if k == "title":
                    self.axis[which]["title_user"] = True

    def set_series(self, key: str, **kw) -> None:
        o = self.series_style.setdefault(key, {})
        for k, v in kw.items():
            if v is None:
                o.pop(k, None)
            else:
                o[k] = v

    def set_frame(self, **kw) -> None:
        for k, v in kw.items():
            if v is None:
                self.frame.pop(k, None)
            else:
                self.frame[k] = v

    def set_page(self, canvas_mm, frame_mm, left_mm, top_mm) -> None:
        """Origin-style page: canvas size plus frame size and position (left/top offsets)."""
        W, H = canvas_mm
        fw, fh = frame_mm
        margins = (left_mm, W - left_mm - fw, H - top_mm - fh, top_mm)
        if min(margins) < 0:
            raise ValueError("The frame does not fit inside the canvas")
        self.size = self.size.model_copy(update={"mode": "canvas", "canvas_mm": (W, H), "margins_mm": margins,
                                                 "frame_mm": (fw, fh)})

    def set_frame_mode(self, frame_mm=None, base_pt=None) -> None:
        upd = {"mode": "frame", "canvas_mm": None, "margins_mm": None}
        if frame_mm:
            upd["frame_mm"] = tuple(frame_mm)
        if base_pt:
            upd["base_pt"] = base_pt
        self.size = self.size.model_copy(update=upd)

    # ------------------------------------------------------------ spec + render
    def build(self) -> FigureSpec:
        if self.path is None:
            raise ValueError("No file loaded")
        if self.fixed is not None:
            self.spec = self._build_fixed()
            return self.spec
        if getattr(self, "heatmap", False):
            spec = matrix_spec(self.path, self.sheet, size=self.size) if self.heatmap_opts.get("force") else \
                auto_spec(self.path, self.sheet, size=self.size)
            if spec.heatmap is not None and self.heatmap_norm != "none":
                spec.heatmap = spec.heatmap.model_copy(update={"normalize": self.heatmap_norm})
            if spec.heatmap is not None:
                upd = {k: v for k, v in self.heatmap_opts.items() if k in ("cmap", "values", "colorbar",
                                                                           "colorbar_title")}
                spec.heatmap = spec.heatmap.model_copy(update=upd)
            for which in ("x", "y"):
                upd = {k: v for k, v in self.axis[which].items()          # U-001: what a colour map uses
                       if k in ("title", "major", "reverse", "tick_labels", "title_offset_mm")}
                if upd:
                    setattr(spec, which, getattr(spec, which).model_copy(update=upd))
            if self.frame:
                spec.frame = FrameStyle(**self.frame)
            self._apply_annotations(spec)
            self.spec = FigureSpec.model_validate(spec.model_dump())
            return self.spec
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        ys = [k for k, v in self.roles.items() if v == "y"]
        group = next((k for k, v in self.roles.items() if v == "group"), None)
        y2 = [k for k, v in self.roles.items() if v == "y2"]
        formulas = dict(self.formulas or {})
        if not x and ys:                          # no X: plot against the row number (Origin does the same)
            x = self.row_x()
            formulas[x] = "row"
        if not x or not ys:
            raise ValueError("Choose one X column and at least one Y column")

        def log_of(which):
            sc = self.axis[which].get("scale")
            return None if sc is None else sc == "log"

        spec = auto_spec(self.path, self.sheet, x=x, y=ys, group=group, xlog=log_of("x"), ylog=log_of("y"),
                         quantities=self.quantities or None, size=self.size, y2=y2, y2log=log_of("y2"),
                         formulas=formulas or None)
        errs = {k for k, v in self.roles.items() if v == "yerr"}
        cols = list(self.df.columns)
        for i, s in enumerate(spec.series):        # error bars only from columns marked "Y error"
            e = s.yerr if s.yerr in errs else None
            if e is None and s.y in cols:          # a column marked by hand: the one right after this Y
                j = cols.index(s.y) + 1
                e = cols[j] if j < len(cols) and cols[j] in errs else None
            if e != s.yerr:
                spec.series[i] = s.model_copy(update={"yerr": e})
        series = []
        for s in self._preset_series(spec.series):
            upd = {"kind": self.kind} if self.kind else {}
            upd.update({k: v for k, v in self.series_style.get(series_key(s), {}).items() if k in SERIES_KEYS})
            series.append(s.model_copy(update=upd) if upd else s)
        if self.stack is True and len(series) > 1:
            series = stack_offsets([s.model_copy(update={"y_offset": 0.0}) for s in series], self.df)
            spec.y = spec.y.model_copy(update={"tick_labels": False})
        elif self.stack is False:
            series = [s.model_copy(update={"y_offset": 0.0}) for s in series]
        spec.series = series
        shown = [s for s in series if s.visible]
        if shown and all(s.stat != "none" for s in shown):
            # B-015: a distribution plots the Y values along X; Y becomes probability or count
            cdf = all(s.stat == "cdf" for s in shown)
            xs = self.axis["x"].get("scale") or spec.y.scale
            spec.x = Axis(title=spec.y.title, scale=xs)
            norm = shown[0].hist_norm
            ysc = self.axis["y"].get("scale") or "linear"          # O-016: the user's Y scale (probability, log)
            spec.y = Axis(title="Cumulative probability (%)", range=(0, 100), major=20, scale=ysc) if cdf else \
                Axis(title={"count": "Count", "percent": "Frequency (%)", "fraction": "Frequency"}[norm], scale=ysc)
            if not cdf:
                spec.legends = spec.legends if len(shown) > 1 else []
        if shown and all(s.kind == "box" and s.box_group == "series" for s in shown):
            # O-002: one box per column - the column names under the boxes say it all
            spec.x = spec.x.model_copy(update={"title": ""})
            spec.legends = []
        if any(s.axis == "right" for s in series) and spec.y2 is None:
            spec.y2 = Axis()
        for which in ("x", "y", "y2"):
            cur = getattr(spec, which)
            if cur is None:
                continue
            upd = {k: v for k, v in self.axis[which].items() if k in AXIS_KEYS and k != "scale"}
            if upd:
                setattr(spec, which, cur.model_copy(update=upd))
        if self.legend:
            vis = self.legend.get("visible", bool(spec.legends))
            spec.legends = [Legend(**{k: self.legend[k] for k in LEGEND_KEYS if k in self.legend})] if vis else []
        self._apply_legend_entries(spec)
        if self.frame:
            spec.frame = FrameStyle(**self.frame)
        self._apply_annotations(spec)
        self.spec = FigureSpec.model_validate(spec.model_dump())
        return self.spec

    def render(self) -> RenderResult:
        spec = self.build()
        self.result = render(spec, ".")
        return self.result

    def png(self, dpi: float = 110) -> bytes:
        """PNG of the last render (the same Figure the export writes)."""
        buf = io.BytesIO()
        self.result.fig.savefig(buf, format="png", dpi=dpi, facecolor="white")
        return buf.getvalue()

    def svg(self) -> bytes:
        buf = io.BytesIO()
        self.result.fig.savefig(buf, format="svg", facecolor="white", metadata={"Date": None})
        return buf.getvalue()

    def preview_png(self, dpi: float = 110) -> bytes:
        self.render()
        return self.png(dpi)

    def save_ncdl(self, out) -> Path:
        """F-016: the figure, its whole data and the measured file in one .ncdl file."""
        from ..export.bundle import save_bundle
        spec = self.build()
        raw = read_table(self.path, self.sheet)       # before formulas (they live in the spec)
        res = self.result or self.render()
        return save_bundle(spec, self.path, raw.to_csv(index=False), Path(out), png=self.png(300) if res else None)

    def open_ncdl(self, path) -> None:
        from ..export.bundle import ncdl_from_png, open_bundle
        path = Path(path)
        if path.suffix.lower() == ".png":            # an image exported by NCDL Plot carries its .ncdl
            inner = ncdl_from_png(path)
            if inner is None:
                raise ValueError(f"{path.name} has no NCDL figure inside (only images exported by NCDL Plot do)")
            path = inner
        self.load_figure(open_bundle(path))

    def device_numbers(self) -> list[tuple[str, str]]:
        """B-041: on/off ratio and SS for every current-vs-voltage curve (Checks tab)."""
        from ..core.extract import describe, transfer_numbers
        from ..common.tables import row_mask
        from ..common.units import unit_base
        if self.spec is None or self.df is None or self.spec.heatmap is not None:
            return []
        info = {c.name: c for c in self.columns}
        out = []
        for s in self.spec.series:
            if not s.visible or s.stat != "none" or s.x not in self.df.columns or s.y not in self.df.columns:
                continue
            if self.quantity(s.x) != "voltage" or self.quantity(s.y) != "current":
                continue
            xl = info[s.x].label if s.x in info else str(s.x)
            if not re.match(r"(?i)\s*(v_?\{?g|vgs|gate|게이트)", xl):    # gate sweeps only (not memristor I-V)
                continue
            m = row_mask(self.df, s.where)
            fx = unit_base(info[s.x].unit)[0] if s.x in info and info[s.x].unit else 1.0
            fy = unit_base(info[s.y].unit)[0] if s.y in info and info[s.y].unit else 1.0
            n = transfer_numbers(self.df[s.x].to_numpy(dtype=float)[m] * fx,
                                 self.df[s.y].to_numpy(dtype=float)[m] * fy)
            if n:
                out.append((s.label or s.y, describe(n)))
        return out

    def export(self, out_dir, basename: str | None = None, formats=("svg", "pdf", "png"),
               carry_data: bool = True) -> list[Path]:
        """Images (+ spec .json). carry_data: the PNG also holds the whole .ncdl (F-016 step 2), so dropping
        that PNG back on the window re-opens the editable figure."""
        res = self.result or self.render()
        files = save(res, out_dir, basename=basename or self.path.stem, formats=list(formats))
        pngs = [f for f in files if str(f).lower().endswith(".png")]
        if carry_data and pngs:
            import tempfile

            from ..export.bundle import embed_in_png
            with tempfile.TemporaryDirectory() as td:
                nc = self.save_ncdl(Path(td) / "figure.ncdl")
                for f in pngs:
                    embed_in_png(f, nc)
        return files

    # ------------------------------------------------------------ templates (size + frame + legend style)
    def template_dict(self) -> dict:
        return {"size": self.size.model_dump(mode="json"), "frame": dict(self.frame), "legend": dict(self.legend),
                "axis_style": {w: {k: v for k, v in a.items() if k in ("minor", "decimals", "color")}
                               for w, a in self.axis.items()}}

    def save_template(self, name: str, folder: Path | None = None) -> Path:
        folder = folder or TEMPLATE_DIR
        folder.mkdir(parents=True, exist_ok=True)
        p = folder / f"{name}.json"
        p.write_text(json.dumps(self.template_dict(), indent=2, ensure_ascii=False), encoding="utf-8")
        return p

    def apply_template(self, path: Path) -> None:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        self.size = Size.model_validate(d["size"])
        self.frame = dict(d.get("frame", {}))
        self.legend = dict(d.get("legend", {}))
        for w, a in d.get("axis_style", {}).items():
            self.axis.setdefault(w, {}).update(a)

    @staticmethod
    def templates(folder: Path | None = None) -> list[Path]:
        folder = folder or TEMPLATE_DIR
        return sorted(folder.glob("*.json")) if folder.exists() else []
