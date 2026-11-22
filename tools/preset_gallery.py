"""Reference figure for every built-in preset on the synthetic sample it is meant for.

    python tools/preset_gallery.py      -> benchmarks/out/presets/<preset>.png and benchmarks/out/presets.png

Use it to see what a preset gives before handing presets to users, and after changing core/recipe.py.
"""
from __future__ import annotations

import os
import sys
import warnings
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
warnings.filterwarnings("ignore")

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from ncdlplot.core import preset as presets  # noqa: E402
from ncdlplot.gui.session import Session  # noqa: E402

OUT = ROOT / "benchmarks" / "out" / "presets"
SYN = ROOT / "samples" / "synthetic"
SAMPLE = [("ltp", "ltp_ltd.csv"), ("memristor", "memristor_iv.txt"), ("output", "output_long.csv"),
          ("ppf", "ppf.csv"), ("pulse", "pulse_response.csv"), ("raman", "raman.csv"),
          ("retention", "retention.csv"), ("linear", "transfer_keithley_like.csv")]


def sample_for(name: str) -> Path:
    low = name.lower()
    return SYN / next((f for key, f in SAMPLE if key in low), "keithley_transfer_like.xls")


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    tiles = []
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    for pr, _path, builtin in presets.available(user_dir=ROOT / "_no_user_presets_"):
        if not builtin:
            continue
        data = sample_for(pr.name)
        s = Session()
        s.preset = pr
        s.load(data)
        s.render()
        f = OUT / (pr.file_name()[:-5] + ".png")
        f.write_bytes(s.png(200))
        im = Image.open(f).convert("RGB")
        im.thumbnail((800, 800))
        tile = Image.new("RGB", (820, im.height + 50), "white")
        tile.paste(im, (10, 45))
        ImageDraw.Draw(tile).text((10, 10), f"{pr.name}  <-  {data.name}", fill="black", font=font)
        tiles.append(tile)
        print(f"{pr.name:28} {data.name}")
    cols = 3
    w = 820 * cols
    rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    h = sum(max(t.height for t in r) for r in rows)
    sheet = Image.new("RGB", (w, h), "white")
    y = 0
    for r in rows:
        for i, t in enumerate(r):
            sheet.paste(t, (i * 820, y))
        y += max(t.height for t in r)
    sheet.save(OUT.parent / "presets.png")
    print(f"{len(tiles)} presets -> {OUT.parent / 'presets.png'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
