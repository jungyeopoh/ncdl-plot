"""Command line: `ncdlplot render figure.json` re-creates a figure without the GUI (brief 4.7)."""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .. import __version__
from ..core.renderer import render
from ..core.spec import FigureSpec, parse_value, set_path
from ..export.save import save


def rebase_paths(spec: FigureSpec, from_dir: Path, to_dir: Path) -> FigureSpec:
    data = {}
    for k, src in spec.data.items():
        p = Path(src.path)
        if not p.is_absolute():
            p = (from_dir / p).resolve()
        data[k] = src.model_copy(update={"path": os.path.relpath(p, to_dir.resolve())})
    return spec.model_copy(update={"data": data})


def cmd_render(a) -> int:
    spec_path = Path(a.spec)
    spec = FigureSpec.load(spec_path)
    for item in a.set or []:
        key, val = item.split("=", 1)
        spec = set_path(spec, key, parse_value(val))
    out = Path(a.out) if a.out else spec_path.parent / "out"
    res = render(spec, spec_path.parent)
    res.spec = rebase_paths(spec, spec_path.parent, out)
    formats = a.formats.split(",") if a.formats else None
    files = save(res, out, formats=formats)
    report(res)
    for f in files:
        print("wrote", f)
    return 0


def cmd_validate(a) -> int:
    spec = FigureSpec.load(a.spec)
    res = render(spec, Path(a.spec).parent)
    report(res)
    return 1 if res.overlaps else 0


def cmd_quick(a) -> int:
    from ..io.detect import auto_spec
    out = Path(a.out) if a.out else Path(a.data).parent / "out"
    spec = auto_spec(a.data, sheet=a.sheet, x=a.x, y=a.y, xlog=a.xlog, ylog=a.ylog)
    res = render(spec, ".")
    res.spec = rebase_paths(spec, Path("."), out)
    for f in save(res, out):
        print("wrote", f)
    report(res)
    return 0


def cmd_inspect(a) -> int:
    from ..io.detect import describe
    print(describe(a.data, sheet=a.sheet))
    return 0


def cmd_batch(a) -> int:
    """B-018: ncdlplot batch *.xls --preset "Transfer (log)" -o figs"""
    from ..batch import batch_export, find_preset, summary
    recipe = find_preset(a.preset) if a.preset else None
    files = [f for pat in a.data for f in (sorted(Path().glob(pat)) if any(c in pat for c in "*?[") else [pat])]
    items = batch_export(files, recipe, a.out or "out", formats=a.formats.split(",") if a.formats else ("svg", "png"),
                         sheet=a.sheet)
    print(summary(items))
    return 0 if all(not i.error for i in items) else 1


def cmd_gui(a) -> int:
    from ..gui.main_window import main as gui_main
    return gui_main(["ncdlplot"] + ([a.data] if a.data else []))


def report(res) -> None:
    print(f"frame {res.frame_mm[0]:.2f} x {res.frame_mm[1]:.2f} mm | canvas {res.canvas_mm[0]:.2f} x "
          f"{res.canvas_mm[1]:.2f} mm | base {res.spec.size.base_pt:g} pt")
    for w in res.warnings:
        print("warning:", w)
    for o in res.overlaps:
        print("overlap:", o)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="ncdlplot", description=f"NCDL Plot {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("render", help="render a figure spec (.json)")
    r.add_argument("spec")
    r.add_argument("-o", "--out")
    r.add_argument("--formats", help="e.g. svg,png")
    r.add_argument("--set", action="append", metavar="KEY=VALUE", help="override, e.g. y.scale=log")
    r.set_defaults(fn=cmd_render)
    v = sub.add_parser("validate", help="render in memory and report overlaps/warnings")
    v.add_argument("spec")
    v.set_defaults(fn=cmd_validate)
    q = sub.add_parser("quick", help="detect columns and plot a data file directly")
    q.add_argument("data")
    q.add_argument("-o", "--out")
    q.add_argument("--sheet")
    q.add_argument("--x")
    q.add_argument("--y", action="append")
    q.add_argument("--xlog", action="store_true", default=None)
    q.add_argument("--ylog", action="store_true", default=None)
    q.set_defaults(fn=cmd_quick)
    i = sub.add_parser("inspect", help="show detected quantity and role of each column")
    i.add_argument("data")
    i.add_argument("--sheet")
    i.set_defaults(fn=cmd_inspect)
    b = sub.add_parser("batch", help="many data files, one preset -> figures with the same frame")
    b.add_argument("data", nargs="+", help="files or patterns, e.g. data/*.xls")
    b.add_argument("--preset", help="preset name or .json (default: automatic)")
    b.add_argument("-o", "--out")
    b.add_argument("--formats", help="e.g. svg,png (default svg,png)")
    b.add_argument("--sheet")
    b.set_defaults(fn=cmd_batch)
    g = sub.add_parser("gui", help="open the window (optionally with a data file)")
    g.add_argument("data", nargs="?")
    g.set_defaults(fn=cmd_gui)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
