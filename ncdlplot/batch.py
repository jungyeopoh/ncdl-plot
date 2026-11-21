"""B-018: one recipe, many data files -> figures with the same frame, fonts and axes settings.

The recipe is a preset (built-in, user, or "current settings" from the window): columns are
picked by quantity in every file, so files with different column names still line up.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .core import preset as presets
from .core.preset import Preset


@dataclass
class BatchItem:
    source: Path
    outputs: list[Path] = field(default_factory=list)
    error: str = ""
    warnings: list[str] = field(default_factory=list)


def find_preset(name_or_path: str) -> Preset:
    p = Path(name_or_path)
    if p.suffix.lower() == ".json" and p.exists():
        return presets.load(p)
    for pr, _, _ in presets.available():
        if pr.name.lower() == name_or_path.lower():
            return pr
    names = ", ".join(pr.name for pr, _, _ in presets.available())
    raise ValueError(f"no preset '{name_or_path}' (available: {names})")


def batch_export(files, recipe: Preset | None, out_dir, formats=("svg", "png"), sheet=None) -> list[BatchItem]:
    """Render every file with the recipe; a file that fails is reported and the rest go on."""
    from .gui.session import Session   # Qt-free module despite the package name

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    items, used = [], set()
    for f in files:
        item = BatchItem(Path(f))
        try:
            s = Session()
            s.apply_preset(recipe)
            s.load(item.source, sheet)
            res = s.render()
            base = item.source.stem
            n = 2
            while base in used:               # same file name from two folders
                base = f"{item.source.stem}_{n}"
                n += 1
            used.add(base)
            item.outputs = s.export(out_dir, base, formats)
            item.warnings = [w for w in res.warnings if "Arial" not in w] + [f"overlap: {o}" for o in res.overlaps]
        except Exception as e:   # noqa: BLE001 - one bad file must not stop the batch
            item.error = f"{type(e).__name__}: {e}"
        items.append(item)
    return items


def summary(items: list[BatchItem]) -> str:
    ok = sum(1 for i in items if not i.error)
    lines = [f"{ok}/{len(items)} figures written"]
    for i in items:
        if i.error:
            lines.append(f"  ✗ {i.source.name}: {i.error}")
        elif i.warnings:
            lines.append(f"  ⚠ {i.source.name}: " + "; ".join(i.warnings))
    return "\n".join(lines)
