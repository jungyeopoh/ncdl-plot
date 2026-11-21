"""SVG / PDF / PNG / TIFF at physical size, with the spec embedded (R-EXP-01 ... R-EXP-04)."""
from __future__ import annotations

import io
import json
from pathlib import Path

import matplotlib
from PIL import Image

from .. import RULES_VERSION, __version__
from ..core import theme


def metadata_json(spec) -> str:
    return json.dumps({"program": f"ncdlplot {__version__}", "rules": RULES_VERSION,
                       "spec": spec.model_dump(mode="json")}, ensure_ascii=False, separators=(",", ":"))


def save(result, out_dir: str | Path, basename: str | None = None, formats=None, write_spec: bool = True):
    spec = result.spec
    fig = result.fig
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    name = basename or spec.export.basename or spec.name
    formats = formats or spec.export.formats
    dpi = spec.export.dpi
    matplotlib.rcParams.update(theme.rc_params(spec.size.base_pt, spec.size.scale_lines_with_base))
    meta = metadata_json(spec)
    face = "none" if spec.export.transparent else "white"
    written = []
    for fmt in formats:
        p = out_dir / f"{name}.{fmt}"
        if fmt == "svg":
            fig.savefig(p, format="svg", facecolor=face,
                        metadata={"Date": None, "Creator": f"ncdlplot {__version__}",
                                  "Description": meta, "Title": spec.name})
        elif fmt == "pdf":
            fig.savefig(p, format="pdf", facecolor=face,
                        metadata={"CreationDate": None, "ModDate": None, "Creator": f"ncdlplot {__version__}",
                                  "Subject": f"NCDL Plot rules v{RULES_VERSION}", "Title": spec.name})
        elif fmt == "png":
            fig.savefig(p, format="png", dpi=dpi, facecolor=face, transparent=spec.export.transparent,
                        metadata={"Software": f"ncdlplot {__version__}", "Description": meta})
        elif fmt == "tiff":
            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=dpi, facecolor=face, transparent=spec.export.transparent)
            buf.seek(0)
            im = Image.open(buf)
            if not spec.export.transparent:
                im = im.convert("RGB")
            im.save(p, format="TIFF", dpi=(dpi, dpi), compression="tiff_lzw")
        written.append(p)
    if write_spec:
        sp = out_dir / f"{name}.json"
        sp.write_text(spec.to_json(), encoding="utf-8")
        written.append(sp)
    return written
