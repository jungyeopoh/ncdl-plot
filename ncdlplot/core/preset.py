"""Presets (F-014): a named figure recipe you pick before dropping a file in.

A preset says which quantity goes on X / Y / Y right, the plot type and colours (palette or an explicit
style per series, in order), axis settings, frame, size and legend. Built-in presets ship with the program
(ncdlplot/presets); your own live in ~/.ncdlplot/presets and win over a built-in of the same name.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict

from .spec import Size

BUILTIN_DIR = Path(__file__).resolve().parents[1] / "presets"
USER_DIR = Path.home() / ".ncdlplot" / "presets"
SERIES_STYLE_KEYS = ("kind", "color", "marker", "marker_fill", "marker_size", "marker_edge_width",
                     "line_style", "line_width", "fit", "fit_text", "stat", "bins", "bar_width")


class Preset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    description: str = ""
    x_quantity: Optional[str] = None
    y_quantity: Optional[str] = None
    y2_quantity: Optional[str] = None
    kind: Optional[Literal["line", "scatter", "line+symbol"]] = None
    symbols_per_curve: Optional[int] = None        # thin symbols to about this many per curve
    palette: Literal["auto", "origin", "gradient", "reds", "single"] = "auto"
    single_color: str = "#000000"
    series_styles: list[dict] = []                 # explicit style per series, used in order (cycled)
    axis: dict[str, dict] = {}                     # x / y / y2 axis settings (same keys as the axes grid)
    legend: dict = {}
    frame: dict = {}
    size: Optional[Size] = None

    def file_name(self) -> str:
        return re.sub(r"[^\w\-]+", "_", self.name).strip("_") + ".json"


def load(path: Path) -> Preset:
    return Preset.model_validate_json(Path(path).read_text(encoding="utf-8"))


def save(preset: Preset, folder: Path | None = None) -> Path:
    folder = folder or USER_DIR
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / preset.file_name()
    p.write_text(json.dumps(preset.model_dump(mode="json", exclude_defaults=True), indent=2, ensure_ascii=False),
                 encoding="utf-8")
    return p


def available(user_dir: Path | None = None) -> list[tuple[Preset, Path, bool]]:
    """(preset, path, is_builtin), user presets first; a user preset hides a built-in of the same name."""
    user_dir = user_dir or USER_DIR
    out, names = [], set()
    for folder, builtin in ((user_dir, False), (BUILTIN_DIR, True)):
        if not folder.exists():
            continue
        for p in sorted(folder.glob("*.json")):
            try:
                pr = load(p)
            except Exception:  # a broken file must not hide the others
                continue
            if pr.name in names:
                continue
            names.add(pr.name)
            out.append((pr, p, builtin))
    return out
