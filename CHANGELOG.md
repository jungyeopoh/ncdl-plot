# Changelog

## 0.1.0.dev4 (2026-11-22, nightly)
- Right y axis: a second measured quantity (e.g. pulse voltage next to current) goes on a twin axis with its own
  range/scale; each side takes its series colour; primary data drawn on top. GUI role "Y (right)".
- Sweep arrows are opt-in (PI adds arrows in PowerPoint).

## 0.1.0.dev3 (2026-11-22, nightly)
- Sweep-direction arrowheads on round-trip sweeps (transfer hysteresis, memristor I-V legs 0->+V->0->-V->0).
- Auto y range leaves headroom when a curve reaches the range end (zero baseline kept); edge symbols drawn whole.

## 0.1.0.dev2 (2026-11-22, nightly)
- GUI v0 (`ncdlplot gui [file]`): drag-drop file, column panel (quantity and role dropdowns, X<->Y swap), axis boxes
  (title, range, step, log, reverse; empty = automatic), size (frame mm, base pt), Fit/100% zoom, export svg+pdf+png+json.
- Choosing a Y column as X puts the old X in its place; one axis plots one kind of quantity (others listed as a note).
- PI data folder `samples/private/` is git-ignored.

## 0.1.0.dev1 (2026-11-22, nightly)
- Spec schema (pydantic), theme from STYLE_RULES v0.1, single renderer, frame/canvas sizing, auto legend placement, overlap report.
- Export SVG (text kept, size in pt, spec in metadata), PDF (Type 42), PNG/TIFF 600 dpi with DPI info; spec .json next to each figure.
- CLI: `render`, `validate`, `quick`, `inspect`.
- Column detection: quantity from unit/name/value shape; X/Y/group/constant/flag roles; log and unit-prefix choice; legend labels from headers.
- Loader: CSV/TSV/TXT with metadata lines, XLSX, Keysight EasyEXPERT-like tagged rows.
- Gates: R7a c-f reproduced from specs (<1.2% pixels differ), fonts/sizes in SVG, frame +-0.1 mm, tick labels inside range, deterministic SVG.
