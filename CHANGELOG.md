# Changelog

## 0.1.0.dev1 (2026-11-22, nightly)
- Spec schema (pydantic), theme from STYLE_RULES v0.1, single renderer, frame/canvas sizing, auto legend placement, overlap report.
- Export SVG (text kept, size in pt, spec in metadata), PDF (Type 42), PNG/TIFF 600 dpi with DPI info; spec .json next to each figure.
- CLI: `render`, `validate`, `quick`, `inspect`.
- Column detection: quantity from unit/name/value shape; X/Y/group/constant/flag roles; log and unit-prefix choice; legend labels from headers.
- Loader: CSV/TSV/TXT with metadata lines, XLSX, Keysight EasyEXPERT-like tagged rows.
- Gates: R7a c-f reproduced from specs (<1.2% pixels differ), fonts/sizes in SVG, frame +-0.1 mm, tick labels inside range, deterministic SVG.
