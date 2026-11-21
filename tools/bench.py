"""Benchmark gallery for the improvement loop.

Renders every benchmark (R7a specs + auto-plots of each sample file), runs the rule checks,
writes benchmarks/out/report.json and a labelled montage benchmarks/out/gallery.png.
Usage: python tools/bench.py [--only NAME]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from ncdlplot.core import checks  # noqa: E402
from ncdlplot.core.renderer import render  # noqa: E402
from ncdlplot.core.spec import FigureSpec  # noqa: E402
from ncdlplot.export.save import save  # noqa: E402
from ncdlplot.io.detect import auto_spec  # noqa: E402

OUT = ROOT / "benchmarks" / "out"


def cases():
    for p in sorted((ROOT / "examples" / "R7a").glob("Fig_R7a_*.json")):
        yield p.stem, (lambda p=p: (FigureSpec.load(p), p.parent))
    for p in sorted((ROOT / "samples").rglob("*")):
        if "private" in p.relative_to(ROOT / "samples").parts:
            continue   # PI files: checked privately, never part of the shared gallery
        if p.is_file() and p.suffix.lower() in (".csv", ".txt", ".tsv", ".xlsx", ".xls", ".dat"):
            yield "auto_" + p.stem, (lambda p=p: (auto_spec(p), ROOT))


def label(im: Image.Image, text: str) -> Image.Image:
    W = im.width
    out = Image.new("RGB", (W, im.height + 40), "white")
    out.paste(im, (0, 40))
    d = ImageDraw.Draw(out)
    try:
        f = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 22)
    except OSError:
        f = ImageFont.load_default()
    d.text((8, 8), text, fill="black", font=f)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    report, tiles = [], []
    for name, make in cases():
        if a.only and a.only not in name:
            continue
        t0 = time.perf_counter()
        entry = {"name": name}
        try:
            spec, base = make()
            spec = spec.model_copy(update={"name": name})
            res = render(spec, base)
            t_render = time.perf_counter() - t0
            save(res, OUT, formats=["svg", "png"], write_spec=False)
            svg = OUT / f"{name}.svg"
            problems = checks.check_svg(svg, spec.size.base_pt) + checks.check_ticks(res)
            if spec.size.mode == "frame":
                fw, fh = checks.svg_frame_mm(svg)
                if abs(fw - spec.size.frame_mm[0]) > 0.1 or abs(fh - spec.size.frame_mm[1]) > 0.1:
                    problems.append(f"frame {fw:.2f}x{fh:.2f} mm != {spec.size.frame_mm}")
            entry.update(ok=not problems, problems=problems, overlaps=res.overlaps,
                         warnings=[w for w in res.warnings if "Arial" not in w],
                         render_s=round(t_render, 3), frame_mm=[round(v, 2) for v in res.frame_mm],
                         x=spec.x.title, y=spec.y.title, yscale=spec.y.scale, xscale=spec.x.scale,
                         n_series=len(spec.series))
            im = Image.open(OUT / f"{name}.png").convert("RGB")
            im.thumbnail((900, 900))
            tag = "OK" if not problems and not res.overlaps else f"{len(problems)} rule, {len(res.overlaps)} overlap"
            tiles.append(label(im, f"{name}  [{tag}]"))
        except Exception as e:  # a crash is a failed benchmark, never a crashed loop
            entry.update(ok=False, problems=[f"{type(e).__name__}: {e}"])
        report.append(entry)
        print(f"{'PASS' if entry.get('ok') and not entry.get('overlaps') else 'FAIL'}  {name}  "
              f"{entry.get('problems') or ''} {entry.get('overlaps') or ''}")
    (OUT / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    if tiles:
        cols = 3
        tw = max(t.width for t in tiles)
        th = max(t.height for t in tiles)
        rows = (len(tiles) + cols - 1) // cols
        M = Image.new("RGB", (cols * tw, rows * th), "white")
        for i, t in enumerate(tiles):
            M.paste(t, ((i % cols) * tw, (i // cols) * th))
        M.save(OUT / "gallery.png")
    n_ok = sum(1 for e in report if e.get("ok") and not e.get("overlaps"))
    print(f"{n_ok}/{len(report)} benchmarks clean")


if __name__ == "__main__":
    main()
