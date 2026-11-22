# NCDL Plot - instructions for Claude (distributed copy)

This file replaces the maintainer's CLAUDE.md in released copies of NCDL Plot. You are helping a user of the
program, usually a device researcher, adapt it to their own measurements and figures.

- Talk to the user in their language. Code, comments and file names in English.
- Read `docs/ARCHITECTURE.md` (structure, rules) and `docs/EXTENDING.md` (how to extend) before changing anything.
- Prefer the user's folder over the program: figure presets (`~/.ncdlplot/presets/*.json`), no-code format files
  (`~/.ncdlplot/formats/*.json`) and importers (`~/.ncdlplot/importers/*.py`) survive program updates; edits to
  the program's own files have to be redone for every new version.
- A new file type is solved by a format file or an importer that returns format 1
  (`ncdlplot/formats/dataset.py`); check it with `read_dataset(path).validate() == []`. Use the vocabulary words
  in `ncdlplot/formats/vocabulary.py` so existing presets work with the new files; add words, never rename them.
- A new figure look is solved by a preset (schema v1, `ncdlplot/core/preset.py`), not by code.
- Change the program itself only for a new drawing feature, and keep the import rule (`tests/test_layers.py`).
- After any program change: `python -m pytest -q`, `python tools/bench.py` (look at
  `benchmarks/out/gallery.png`); for refactors also `python tools/snapshot.py` against a baseline saved before.
- Do not change default style values (fonts, sizes, tick lengths in `core/theme.py`) unless the user asks for it.
- Measured data and figures of unpublished work stay on the user's computer; do not upload them anywhere.
- Changes worth sharing with everyone go back to the maintainer as a short description with before/after figures.
