"""Figure presets: the part of NCDL Plot users are expected to edit (format: preset schema v1).

A preset is a JSON file that says, for ANY data set in format 1 (formats/dataset.py), whatever importer made it:
  - which columns to plot, by meaning, not by column name:
        "x":  {"quantity": "voltage", "terminal": "gate"}
        "y":  {"quantity": "current", "terminal": ["drain", "gate"]}
        "y2": {"quantity": "voltage"}                 (right axis)
    words from formats/vocabulary.py. A terminal is a preference: if no column has it, any column of that
    quantity is used.
  - how the curves look: "kind" (line / scatter / line+symbol), "palette" (auto / origin / gradient / reds /
    rainbow (violet -> red, e.g. pulse amplitudes) / grey_highlight (all grey, the last curve red) /
    single + "single_color"), "series_styles" (a style per curve, in order), and "styles": rules by meaning,
        {"when": {"terminal": "gate", "quantity": "current"}, "set": {"line_style": "dash", "color": "group"}}
    "when" keys: quantity, terminal, secondary, axis (left/right), column (regular expression on the name);
    "set" keys: the curve style keys below; "color": "group" = the colour of the first curve of its run.
  - axes ("axis": {"x": {...}, "y": {...}, "y2": {...}}), "legend", "frame" and "size" (Figure panel values).

Built-in presets ship with the program (ncdlplot/presets); your own live in ~/.ncdlplot/presets and win over a
built-in of the same name. Every file carries "schema_version"; older files are converted when read
(`migrate`), files from a newer program are refused with a message instead of being misread. A file that
cannot be used is listed by `problems()` (shown in the window) instead of silently disappearing.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, ValidationError, field_validator

from .spec import Size

BUILTIN_DIR = Path(__file__).resolve().parents[1] / "presets"
USER_DIR = Path.home() / ".ncdlplot" / "presets"
SCHEMA_VERSION = 1

SERIES_STYLE_KEYS = ("kind", "color", "marker", "marker_fill", "marker_size", "marker_edge_width",
                     "line_style", "line_width", "fit", "fit_text", "stat", "bins", "bar_width", "hist_norm",
                     "box_group", "box_points", "marker_edge_color", "connect", "error_style", "error_cap")
RULE_WHEN_KEYS = ("quantity", "terminal", "secondary", "axis", "column")


class ColumnPick(BaseModel):
    """Which column(s) an axis takes, by meaning (formats/vocabulary.py)."""
    model_config = ConfigDict(extra="forbid")
    quantity: str
    terminal: Optional[Union[str, list[str]]] = None

    def terminals(self) -> list[str] | None:
        if self.terminal is None:
            return None
        return [self.terminal] if isinstance(self.terminal, str) else list(self.terminal)


class StyleRule(BaseModel):
    """Curve style by meaning: every curve whose column matches `when` gets `set`."""
    model_config = ConfigDict(extra="forbid")
    when: dict
    set: dict

    @field_validator("when")
    @classmethod
    def _when_keys(cls, v: dict) -> dict:
        bad = [k for k in v if k not in RULE_WHEN_KEYS]
        if bad:
            raise ValueError(f"unknown 'when' key(s) {bad}; use {list(RULE_WHEN_KEYS)}")
        return v

    @field_validator("set")
    @classmethod
    def _set_keys(cls, v: dict) -> dict:
        bad = [k for k in v if k not in SERIES_STYLE_KEYS]
        if bad:
            raise ValueError(f"unknown 'set' key(s) {bad}; use {list(SERIES_STYLE_KEYS)}")
        return v


class Preset(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: int = SCHEMA_VERSION
    name: str
    description: str = ""
    x: Optional[ColumnPick] = None
    y: Optional[ColumnPick] = None
    y2: Optional[ColumnPick] = None
    kind: Optional[Literal["line", "scatter", "line+symbol"]] = None
    palette: Literal["auto", "origin", "gradient", "reds", "single", "rainbow", "grey_highlight"] = "auto"
    single_color: str = "#000000"
    series_styles: list[dict] = []                 # explicit style per series, used in order (cycled)
    styles: list[StyleRule] = []                   # style rules by meaning, applied last
    axis: dict[str, dict] = {}                     # x / y / y2 axis settings (same keys as the axes grid)
    legend: dict = {}
    frame: dict = {}
    size: Optional[Size] = None

    def file_name(self) -> str:
        return re.sub(r"[^\w\-]+", "_", self.name).strip("_") + ".json"


class PresetError(ValueError):
    """A preset file that cannot be used, with the reason in plain words."""


def migrate(d: dict) -> dict:
    """Any older preset file (dict) -> the current schema. Version 0 = files before schema_version existed."""
    d = dict(d)
    v = d.get("schema_version", 0)
    if not isinstance(v, int) or v > SCHEMA_VERSION:
        raise PresetError(f"made by a newer NCDL Plot (preset format {v}, this program reads up to "
                          f"{SCHEMA_VERSION}); update the program")
    if v == 0:
        for axis in ("x", "y", "y2"):
            q = d.pop(f"{axis}_quantity", None)
            if q:
                d[axis] = {"quantity": q}
        d.pop("symbols_per_curve", None)       # F-018: symbols on every point; thinning was removed
        d["schema_version"] = 1
    return d


def _readable(e: ValidationError) -> str:
    parts = []
    for err in e.errors()[:3]:
        loc = ".".join(str(x) for x in err["loc"])
        parts.append(f"{loc}: {err['msg']}" if loc else err["msg"])
    return "; ".join(parts)


def from_dict(d: dict) -> Preset:
    try:
        return Preset.model_validate(migrate(d))
    except ValidationError as e:
        raise PresetError(_readable(e)) from None


def load(path: Path) -> Preset:
    path = Path(path)
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise PresetError(f"{path.name}: not valid JSON (line {e.lineno}: {e.msg})") from None
    if not isinstance(d, dict):
        raise PresetError(f"{path.name}: a preset file holds one {{...}} object")
    try:
        return from_dict(d)
    except PresetError as e:
        raise PresetError(f"{path.name}: {e}") from None


def to_dict(preset: Preset) -> dict:
    d = preset.model_dump(mode="json", exclude_defaults=True)
    return {"schema_version": SCHEMA_VERSION} | {k: v for k, v in d.items() if k != "schema_version"}


def save(preset: Preset, folder: Path | None = None) -> Path:
    folder = folder or USER_DIR
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / preset.file_name()
    p.write_text(json.dumps(to_dict(preset), indent=2, ensure_ascii=False), encoding="utf-8")
    return p


_problems: dict[str, list[str]] = {}


def available(user_dir: Path | None = None) -> list[tuple[Preset, Path, bool]]:
    """(preset, path, is_builtin), user presets first; a user preset hides a built-in of the same name.
    Files that cannot be used are skipped here and listed by problems()."""
    user_dir = user_dir or USER_DIR
    out, names, bad = [], set(), []
    for folder, builtin in ((user_dir, False), (BUILTIN_DIR, True)):
        if not folder.exists():
            continue
        for p in sorted(folder.glob("*.json")):
            try:
                pr = load(p)
            except PresetError as e:   # a broken file must not hide the others
                bad.append(str(e))
                continue
            if pr.name in names:
                continue
            names.add(pr.name)
            out.append((pr, p, builtin))
    _problems[str(user_dir)] = bad
    return out


def problems(user_dir: Path | None = None) -> list[str]:
    """Preset files skipped by the last available() call, each with the reason."""
    user_dir = user_dir or USER_DIR
    if str(user_dir) not in _problems:
        available(user_dir)
    return list(_problems[str(user_dir)])
