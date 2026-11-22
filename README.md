# NCDL Plot

Origin-style publication XY plots from data files. Same input -> same figure; sizes in mm and pt,
so a figure pasted into PowerPoint at 100% keeps its font sizes. Runs locally, no AI or network needed.

```
pip install -e ".[gui]"               # Python 3.11+  (Windows: run_ncdlplot.bat, or the NCDLPlot.exe build)
ncdlplot gui                          # the window: drop a file, or Ctrl+V cells copied in Excel
ncdlplot quick data.csv               # detect columns, plot, write data.svg/pdf/png + data.json
ncdlplot inspect data.csv             # what each column was detected as
ncdlplot render figure.json           # re-create a figure from its spec
ncdlplot render figure.json --set y.scale=log --set x.range=0,5
ncdlplot batch data/*.xls --preset "Transfer (log)" -o figs   # many files, same frame
```

What it reads: CSV / TXT / DAT (comma, tab, semicolon, spaces; UTF-8, UTF-16, CP949), Excel (data sheet
picked automatically), Keithley 4200A-SCS exports (runs, test setup), Keysight EasyEXPERT tagged text,
Origin-style name / unit / comment header rows, clock-time columns, side-by-side data sets.

What it draws: lines, symbols, line + symbols, right y axis, log axes with |value|, bars on a name axis,
error bars from std columns, fits (linear, exp, double exp, saturation, power), CDF and histograms,
heatmaps (confusion matrices), stacked spectra, names written next to their curves. Presets on the left of the
window (built-in and your own in `~/.ncdlplot/presets`).

- Structure (read first when changing code): `docs/ARCHITECTURE.md`; decisions: `docs/decisions/`.
- Your own file types: an importer `.py` in `~/.ncdlplot/importers` (example: `examples/importers/`).
- Korean user manual: `docs/manual_ko.md`.
- Rules: `docs/STYLE_RULES_v0.1.md` (rule IDs are cited in the code).
- Brief: `docs/PROJECT_BRIEF.md`. Improvement loop: `loop/PROTOCOL.md`, state in `loop/STATE.md`.
- Tests: `python -m pytest -q`; gallery: `python tools/bench.py` -> `benchmarks/out/gallery.png`.

Disclosure note for papers: figures were plotted with an in-house Python/matplotlib program whose code
was developed with AI assistance; all data and figure designs are the authors' own.
