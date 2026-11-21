"""Side-by-side [expected | rendered | difference] montage plus a numeric diff score."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops, ImageOps


def load(p, size=None):
    im = Image.open(p).convert("L")
    return im.resize(size, Image.LANCZOS) if size else im


def diff_score(expected, rendered, width=900):
    e = load(expected)
    h = round(e.height * width / e.width)
    e = e.resize((width, h), Image.LANCZOS)
    r = load(rendered, (width, h))
    d = np.abs(np.asarray(e, float) - np.asarray(r, float))
    return float(d.mean()), float((d > 64).mean()), e, r, Image.fromarray(255 - d.clip(0, 255).astype("uint8"))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    pairs = list(zip(sys.argv[2::2], sys.argv[3::2]))
    rows = []
    for exp, ren in pairs:
        mean, frac, e, r, d = diff_score(exp, ren)
        print(f"{Path(ren).name}: mean abs diff {mean:.2f}/255, pixels >25% off: {frac * 100:.2f}%")
        row = Image.new("L", (e.width * 3 + 20, e.height), 255)
        row.paste(e, (0, 0)); row.paste(r, (e.width + 10, 0)); row.paste(ImageOps.autocontrast(d), (2 * e.width + 20, 0))
        rows.append(row)
    W = max(r.width for r in rows)
    M = Image.new("L", (W, sum(r.height for r in rows)), 255)
    y = 0
    for r in rows:
        M.paste(r, (0, y)); y += r.height
    M.save(out)
