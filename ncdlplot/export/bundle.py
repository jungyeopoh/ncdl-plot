"""F-016 step 1: one file per figure.

`<name>.ncdl` is a zip archive (like .docx) holding everything a figure needs:

    manifest.json           format, program version, source file name, whether the original is inside
    figure.json             the figure spec; its data path points inside the archive
    data/original/<file>    the measured file as it was (when <= MAX_ORIGINAL bytes)
    data/table.csv          the whole imported table (all rows and columns, also those not drawn)
    preview.png             the figure as an image

Opening extracts it to ~/.ncdlplot/opened/<hash>/ and re-opens figure.json from there, so the figure,
every row outside the shown range and every curve that is not drawn come back exactly.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

from .. import __version__
from ..core.spec import FigureSpec

FORMAT = "ncdl-figure/1"
MAX_ORIGINAL = 20_000_000          # bytes; larger measured files keep only the imported table
OPEN_DIR = Path.home() / ".ncdlplot" / "opened"


def save_bundle(spec: FigureSpec, source: Path, table_csv: str, out: Path, png: bytes | None = None) -> Path:
    """Write `out` (.ncdl). `source` is the measured file, `table_csv` the imported table before formulas."""
    out = Path(out)
    if out.suffix.lower() != ".ncdl":
        out = out.with_suffix(".ncdl")
    source = Path(source)
    embed = source.exists() and source.stat().st_size <= MAX_ORIGINAL
    inner = f"data/original/{source.name}" if embed else "data/table.csv"
    data = {k: v.model_copy(update={"path": inner}) for k, v in spec.data.items()}
    if not embed:   # the table is plain CSV: no sheet to choose
        data = {k: v.model_copy(update={"sheet": None}) for k, v in data.items()}
    spec = spec.model_copy(update={"data": data})
    manifest = {"format": FORMAT, "program_version": __version__, "source_name": source.name,
                "original_inside": embed, "figure": spec.name}
    tmp = out.with_name(out.name + ".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=1, ensure_ascii=False))
        z.writestr("figure.json", spec.model_dump_json(indent=1))
        z.writestr("data/table.csv", table_csv)
        if embed:
            z.write(source, inner)
        if png:
            z.writestr("preview.png", png)
    tmp.replace(out)                # never leaves a half-written file under the real name
    return out


PNG_KEY = "ncdlplot"               # F-016 step 2: PNG text chunk holding the whole .ncdl (base64 zip)


def embed_in_png(png_path: Path, ncdl_path: Path) -> None:
    """Rewrite a PNG so it carries the .ncdl: the image file alone re-opens the editable figure."""
    import base64

    from PIL import Image, PngImagePlugin
    png_path = Path(png_path)
    im = Image.open(png_path)
    im.load()
    info = PngImagePlugin.PngInfo()
    for k, v in (im.text or {}).items():
        if k != PNG_KEY:
            info.add_text(k, v)
    info.add_text(PNG_KEY, base64.b64encode(Path(ncdl_path).read_bytes()).decode("ascii"), zip=True)
    kw = {"dpi": im.info["dpi"]} if "dpi" in im.info else {}
    im.save(png_path, "PNG", pnginfo=info, **kw)


def ncdl_from_png(png_path: Path, folder: Path | None = None) -> Path | None:
    """The .ncdl hidden in a PNG written by NCDL Plot, saved next to the opened copies; None if absent."""
    import base64

    from PIL import Image
    im = Image.open(png_path)
    im.load()
    data = (im.text or {}).get(PNG_KEY)
    if not data:
        return None
    raw = base64.b64decode(data)
    dest = (folder or OPEN_DIR)
    dest.mkdir(parents=True, exist_ok=True)
    out = dest / f"{Path(png_path).stem}_{hashlib.sha256(raw).hexdigest()[:16]}.ncdl"
    out.write_bytes(raw)
    return out


def open_bundle(path: Path, folder: Path | None = None) -> Path:
    """Extract a .ncdl and return the path of its figure.json (ready for Session.load_figure)."""
    path = Path(path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()[:16]
    dest = (folder or OPEN_DIR) / f"{path.stem}_{digest}"
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        if "figure.json" not in names or "manifest.json" not in names:
            raise ValueError(f"{path.name} is not an NCDL figure file")
        manifest = json.loads(z.read("manifest.json"))
        fmt = str(manifest.get("format", ""))
        if not fmt.startswith("ncdl-figure/"):
            raise ValueError(f"{path.name}: unknown format {manifest.get('format')}")
        if not fmt.split("/")[-1].isdigit() or int(fmt.split("/")[-1]) > int(FORMAT.split("/")[-1]):
            raise ValueError(f"{path.name} was saved by a newer NCDL Plot ({fmt}); update the program")
        for n in names:            # no absolute paths or '..' from a file someone sent
            if n.startswith("/") or ".." in Path(n).parts:
                raise ValueError(f"{path.name}: unsafe entry {n}")
        z.extractall(dest)
    return dest / "figure.json"
