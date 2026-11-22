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
from ..core import theme
from ..core.preset import Preset
from ..core.renderer import RenderResult
from ..pipeline import auto_spec, render
from ..core.spec import Axis, FigureSpec, FrameStyle, Legend, Series, Size
from ..export.save import save
from ..core.auto import assign_roles, stack_offsets
from ..formats.dataset import ColumnInfo
from ..formats.vocabulary import QUANTITIES
from ..io.columns import analyze, is_matrix
from ..io.formulas import apply_formulas
from ..io.importers import read_table

ROLES = ["x", "y", "y2", "group", "yerr", "none"]
ROLE_LABELS = {"x": "X", "y": "Y", "y2": "Y (right)", "group": "Series by", "yerr": "Y error (±)", "none": "—"}
QUANTITY_LABELS = {k: k.capitalize() for k in QUANTITIES} | {"category": "Category (names)"}
AXIS_KEYS = ("title", "scale", "range", "major", "minor", "reverse", "decimals", "color", "absolute",
             "title_offset_mm")
SERIES_KEYS = ("visible", "kind", "color", "marker", "marker_size", "marker_edge_width", "marker_fill",
               "line_style", "line_width", "axis", "label", "fit", "fit_range", "fit_text", "stat", "bins")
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
        self.legend: dict = {}               # visible, loc, frame
        self.kind: str | None = None          # None = automatic (applies to all series)
        self.size = Size()
        self.frame: dict = {}                 # FrameStyle overrides
        self.spec: FigureSpec | None = None
        self.result: RenderResult | None = None
        self.preset: Preset | None = None
        self.fixed: FigureSpec | None = None   # a saved figure being re-edited (B-026)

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
        self.stack = None
        self.heatmap_norm = "none"
        self.quantities = {}
        self.axis = {"x": {}, "y": {}, "y2": {}}
        self.series_style = {}
        self.legend = {}
        self.kind = None
        self.spec = None
        self.fixed = None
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
        self.frame = spec.frame.model_dump(exclude_defaults=True)
        self.size = spec.size
        data = {}
        for k, d in spec.data.items():
            q = Path(d.path)
            data[k] = d.model_copy(update={"path": str(q if q.is_absolute() else (json_path.parent / q).resolve())})
        self.fixed = spec.model_copy(update={"data": data})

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
                upd = {k: self.legend[k] for k in ("loc", "frame") if k in self.legend}
                spec.legends = [first.model_copy(update=upd)] + spec.legends[1:]
        spec.frame = FrameStyle(**self.frame)
        spec.size = self.size
        return FigureSpec.model_validate(spec.model_dump())

    def _structure_changed(self) -> None:
        """Column roles changed: a re-opened figure goes back to automatic building (look is kept)."""
        self.fixed = None

    # ------------------------------------------------------------ undo / redo (B-025)
    STATE = ("roles", "quantities", "axis", "series_style", "legend", "kind", "size", "frame", "preset", "fixed",
             "heatmap", "stack", "heatmap_norm")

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
        def pick(q, exclude):
            cands = [c for c in self.columns if self.quantity(c.name) == q and c.name not in exclude
                     and c.role not in ("constant", "flag") and self.roles.get(c.name) != "yerr"]
            # sweep-like columns make the best X; step columns (few values) are series parameters
            cands.sort(key=lambda c: (c.features.get("blocks", False),
                                      not (c.features.get("sweep") or c.features.get("monotonic")
                                           or c.features.get("repeating"))))
            return cands
        x_now = next((k for k, v in self.roles.items() if v == "x"), None)
        if p.x_quantity and (x_now is None or self.quantity(x_now) != p.x_quantity):
            c = pick(p.x_quantity, set())
            if c:
                for k, v in list(self.roles.items()):
                    if v == "x":
                        self.roles[k] = "none"
                self.roles[c[0].name] = "x"
        x_now = next((k for k, v in self.roles.items() if v == "x"), None)
        group = next((k for k, v in self.roles.items() if v == "group"), None)
        if p.y_quantity:
            ys = [c.name for c in pick(p.y_quantity, {x_now, group})]
            if ys:
                for k, v in list(self.roles.items()):
                    if v in ("y", "y2"):
                        self.roles[k] = "none"
                for y in ys:
                    self.roles[y] = "y"
        if p.y2_quantity:
            for c in pick(p.y2_quantity, {x_now, group}):
                if self.roles.get(c.name) == "none":
                    self.roles[c.name] = "y2"

    def preset_from_current(self, name: str, description: str = "") -> Preset:
        """Snapshot of the current figure as a preset (styles kept per series, in order)."""
        spec = self.build()   # always from the latest edits
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        y = next((k for k, v in self.roles.items() if v == "y"), None)
        y2 = next((k for k, v in self.roles.items() if v == "y2"), None)
        styles = [{k: getattr(s, k) for k in presets.SERIES_STYLE_KEYS if getattr(s, k) is not None}
                  for s in spec.series]
        axis = {w: {k: v for k, v in a.items() if k in AXIS_KEYS and k != "title"} for w, a in self.axis.items()}
        return Preset(name=name, description=description,
                      x_quantity=self.quantity(x) if x else None, y_quantity=self.quantity(y) if y else None,
                      y2_quantity=self.quantity(y2) if y2 else None, series_styles=styles,
                      axis={w: a for w, a in axis.items() if a}, legend=dict(self.legend), frame=dict(self.frame),
                      size=self.size)

    def _preset_series(self, series: list[Series]) -> list[Series]:
        p = self.preset
        if p is None:
            return series
        secondary = {c.name for c in (self.columns or []) if c.features.get("secondary")}
        n = len([s for s in series if s.y not in secondary])
        out = []
        i = -1
        last_color = None
        for s in series:
            if s.y in secondary:          # F-017: gate leakage keeps its dashed style in its run's colour
                out.append(s.model_copy(update={"color": last_color or s.color}))
                continue
            i += 1
            upd: dict = {}
            if p.kind:
                upd["kind"] = p.kind
            if p.symbols_per_curve and (p.kind or s.kind) != "line":
                rows = len(self.df) if self.df is not None else 0
                n_groups = len({x.where[0].value for x in series if x.where}) or 1
                upd["every"] = max(1, round(rows / n_groups / p.symbols_per_curve))
            if p.palette == "origin":
                upd.update(color=theme.ORIGIN_COLORS[i % 10], marker=theme.MARKER_CYCLE[i % 10])
            elif p.palette == "gradient" and n > 1:
                g = theme.LAB_GRADIENT
                upd["color"] = g[round(i * (len(g) - 1) / (n - 1))]
            elif p.palette == "reds":
                upd["color"] = theme.REDS3[i % 3]
            elif p.palette == "single":
                upd["color"] = p.single_color
            if p.series_styles:
                upd.update({k: v for k, v in p.series_styles[i % len(p.series_styles)].items()
                            if k in presets.SERIES_STYLE_KEYS})
            s2 = s.model_copy(update=upd)
            last_color = s2.color
            out.append(s2)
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

    def quantity(self, col: str) -> str:
        return self.quantities.get(col) or next(c.quantity for c in self.columns if c.name == col)

    # ------------------------------------------------------------ corrections (column panel)
    def set_role(self, col: str, role: str) -> None:
        self.heatmap = False        # choosing columns by hand leaves the heatmap view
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
            spec = auto_spec(self.path, self.sheet, size=self.size)
            if spec.heatmap is not None and self.heatmap_norm != "none":
                spec.heatmap = spec.heatmap.model_copy(update={"normalize": self.heatmap_norm})
            for which in ("x", "y"):
                upd = {k: v for k, v in self.axis[which].items() if k == "title"}
                if upd:
                    setattr(spec, which, getattr(spec, which).model_copy(update=upd))
            if self.frame:
                spec.frame = FrameStyle(**self.frame)
            self.spec = FigureSpec.model_validate(spec.model_dump())
            return self.spec
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        ys = [k for k, v in self.roles.items() if v == "y"]
        group = next((k for k, v in self.roles.items() if v == "group"), None)
        y2 = [k for k, v in self.roles.items() if v == "y2"]
        if not x or not ys:
            raise ValueError("Choose one X column and at least one Y column")

        def log_of(which):
            sc = self.axis[which].get("scale")
            return None if sc is None else sc == "log"

        spec = auto_spec(self.path, self.sheet, x=x, y=ys, group=group, xlog=log_of("x"), ylog=log_of("y"),
                         quantities=self.quantities or None, size=self.size, y2=y2, y2log=log_of("y2"),
                         formulas=self.formulas or None)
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
            spec.y = Axis(title="Cumulative probability (%)", range=(0, 100), major=20) if cdf else \
                Axis(title="Count")
            if not cdf:
                spec.legends = spec.legends if len(shown) > 1 else []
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
            spec.legends = [Legend(loc=self.legend.get("loc", "auto"), frame=self.legend.get("frame", True))] \
                if vis else []
        if self.frame:
            spec.frame = FrameStyle(**self.frame)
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
