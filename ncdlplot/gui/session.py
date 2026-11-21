"""GUI state without Qt: file -> detected columns -> user corrections -> spec -> render.

The window only calls these methods, so every GUI action can be tested headless.
"""
from __future__ import annotations

import io
from pathlib import Path

from ..core.renderer import RenderResult, render
from ..core.spec import FigureSpec, Size
from ..export.save import save
from ..io.detect import QUANTITIES, ColumnInfo, analyze, assign_roles, auto_spec
from ..io.loaders import read_table

ROLES = ["x", "y", "y2", "group", "none"]
ROLE_LABELS = {"x": "X", "y": "Y", "y2": "Y (right)", "group": "Series by", "none": "—"}
QUANTITY_LABELS = {k: k.capitalize() for k in QUANTITIES}
AXIS_KEYS = ("title", "scale", "range", "major", "minor", "reverse", "decimals")


class Session:
    def __init__(self):
        self.path: Path | None = None
        self.sheet = None
        self.columns: list[ColumnInfo] = []
        self.roles: dict[str, str] = {}
        self.quantities: dict[str, str] = {}
        self.axis: dict[str, dict] = {"x": {}, "y": {}}
        self.kind: str | None = None          # None = automatic
        self.size = Size()
        self.spec: FigureSpec | None = None
        self.result: RenderResult | None = None

    # ------------------------------------------------------------ data
    def load(self, path, sheet=None) -> None:
        self.path, self.sheet = Path(path), sheet
        df = read_table(self.path, sheet)
        self.columns = assign_roles(analyze(df))
        self.roles = {c.name: (c.role if c.role in ("x", "y", "y2", "group") else "none") for c in self.columns}
        self.quantities = {}
        self.axis = {"x": {}, "y": {}}
        self.kind = None
        self.spec = None

    def quantity(self, col: str) -> str:
        return self.quantities.get(col) or next(c.quantity for c in self.columns if c.name == col)

    # ------------------------------------------------------------ corrections (column panel)
    def set_role(self, col: str, role: str) -> None:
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

    def set_quantity(self, col: str, quantity: str) -> None:
        self.quantities[col] = quantity
        self._drop_auto_titles()

    def swap_xy(self) -> None:
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        y = next((k for k, v in self.roles.items() if v == "y"), None)
        if x and y:
            self.roles[x], self.roles[y] = "y", "x"
            self.axis["x"], self.axis["y"] = self.axis["y"], self.axis["x"]
            self.axis["x"].pop("title", None)
            self.axis["y"].pop("title", None)

    def _drop_auto_titles(self) -> None:
        """Titles follow the columns unless the user typed one."""
        for a in self.axis.values():
            if not a.get("title_user"):
                a.pop("title", None)

    # ------------------------------------------------------------ quick bar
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

    # ------------------------------------------------------------ spec + render
    def build(self) -> FigureSpec:
        if self.path is None:
            raise ValueError("No file loaded")
        x = next((k for k, v in self.roles.items() if v == "x"), None)
        ys = [k for k, v in self.roles.items() if v == "y"]
        group = next((k for k, v in self.roles.items() if v == "group"), None)
        y2 = [k for k, v in self.roles.items() if v == "y2"]
        if not x or not ys:
            raise ValueError("Choose one X column and at least one Y column")
        xlog = None if "scale" not in self.axis["x"] else self.axis["x"]["scale"] == "log"
        ylog = None if "scale" not in self.axis["y"] else self.axis["y"]["scale"] == "log"
        spec = auto_spec(self.path, self.sheet, x=x, y=ys, group=group, xlog=xlog, ylog=ylog,
                         quantities=self.quantities or None, size=self.size, y2=y2)
        for which in ("x", "y"):
            upd = {k: v for k, v in self.axis[which].items() if k in AXIS_KEYS and k != "scale"}
            if upd:
                setattr(spec, which, getattr(spec, which).model_copy(update=upd))
        if self.kind:
            spec.series = [s.model_copy(update={"kind": self.kind}) for s in spec.series]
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

    def preview_png(self, dpi: float = 110) -> bytes:
        self.render()
        return self.png(dpi)

    def export(self, out_dir, basename: str | None = None, formats=("svg", "pdf", "png")) -> list[Path]:
        res = self.result or self.render()
        return save(res, out_dir, basename=basename or self.path.stem, formats=list(formats))
