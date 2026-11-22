"""Architecture rule (docs/ARCHITECTURE.md): which part of ncdlplot may import which.

    formats   the fixed formats (vocabulary, data set)          imports: nothing else
    common    pure helpers (units, tables, labels)              imports: formats
    io        input module: files -> format 1                   imports: formats, common
    core      graph module: format 1 + recipe -> figure         imports: formats, common
    export    output module: drawn figure -> files              imports: formats, common, core.spec, core.theme
    pipeline, gui, cli, batch   join the modules                imports: anything

If this test fails, the change made one module depend on another one's insides: move the shared piece to
`common` or `formats`, or do the joining in `pipeline.py`.
"""
import ast
from pathlib import Path

PKG = Path(__file__).resolve().parents[1] / "ncdlplot"
ALLOWED = {
    "formats": {"formats"},
    "common": {"formats", "common"},
    "io": {"formats", "common", "io"},
    "core": {"formats", "common", "core"},
    "export": {"formats", "common", "export", "core.spec", "core.theme"},
}


def _imports(path: Path) -> set[str]:
    """ncdlplot-internal modules a file imports, as dotted names relative to the package."""
    rel = path.relative_to(PKG).with_suffix("")
    here = list(rel.parts[:-1])
    out = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.ImportFrom):
            if node.level:
                base = here[: len(here) - node.level + 1] if node.level > 1 else here
                mod = ".".join(base + ([node.module] if node.module else []))
            elif node.module and node.module.startswith("ncdlplot"):
                mod = node.module[len("ncdlplot"):].lstrip(".")
            else:
                continue
            for a in node.names:                     # from ..core import theme -> core.theme (a submodule)
                sub = ".".join(x for x in (mod, a.name) if x)
                if (PKG / Path(*sub.split("."))).with_suffix(".py").exists() or (PKG / Path(*sub.split("."))).is_dir():
                    out.add(sub)
                elif mod:
                    out.add(mod)                     # a name inside module `mod`
                # else: `from .. import __version__` -> the package itself, always allowed
        elif isinstance(node, ast.Import):
            out |= {a.name[len("ncdlplot"):].lstrip(".") for a in node.names if a.name.startswith("ncdlplot.")}
    return {m for m in out if m}


def _allowed(layer: str, mod: str) -> bool:
    if mod == "" or mod in ("__init__",):            # ncdlplot.__version__
        return True
    return any(mod == a or mod.startswith(a + ".") for a in ALLOWED[layer])


def test_modules_import_only_what_their_layer_allows():
    bad = []
    for layer in ALLOWED:
        for f in sorted((PKG / layer).rglob("*.py")):
            for mod in _imports(f):
                if not _allowed(layer, mod):
                    bad.append(f"{f.relative_to(PKG)} imports {mod}")
    assert not bad, "layer rule broken:\n" + "\n".join(bad)
