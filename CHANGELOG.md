# Changelog

## 0.1.0.dev13 (2026-12-18, nightly, RTN figure run)
- Asymmetric error bars (O-029, Origin Plus / Minus columns): a curve can have a separate "Y error (−) column"
  (Plots > More); the "Y error" column is then the + error. Works for bars and the shaded band.
- Default figures unchanged (snapshot: 149 figures pixel-identical).

## 0.1.0.dev12 (2026-12-09, nightly, skill run 2; Windows build for the PI 2026-12-13)
- RTN / repeated reads (F-032, PI 12/09): a table with no X column whose columns are all one quantity (e.g. currents of
  four layers) is drawn as one curve per column against "Read number" (1..N); the Data columns table says
  "X: Read number (row index)". Picking an X by hand gives the old plot.
- Text helper inserts (symbols, x₂, x²) apply at once, also inside a curve-name cell (UI-07).
- Legend Entries dialog shows names with sub/superscripts and Greek (UI-06).

## 0.1.0.dev11 (2026-12-09, nightly, first run of the ncdl-plot-loop skill)
- Legend entries (O-026, Origin's legend dialog): number of columns, legend title, hide single entries and
  reorder them in an "Entries..." dialog (tick = shown, drag or Up/Down); the button says how many are hidden.
- Axis fonts (UI-05): "Title font" row per axis (size, auto / bold / regular); number weight in Ticks...
- Text helper (UI-04): the αβ menu has Symbols (°, ±, ×, Ω, ≈, ·); it types into curve names in the Plots
  table, the legend title and the Annotations dialog (own helper row).
- Default figures unchanged (snapshot: 149 figures pixel-identical).

## 0.1.0.dev10 (2026-11-24, nightly, Origin parity from the PI's figure sets)
- Axes panel (F-029): changes apply while typing (no Enter), wrong numbers turn red; the grid shows what a preset
  or file set; only one range end typed keeps the other automatic; Step on a log axis = decades between labels;
  number format per axis (auto / 0.001 / 1E-3 / 10^-3), numbers on/off, title gap in mm.
- Plots table (F-030): "change:" this row / same column in every run (all I_D) / same run / all rows.
- Data columns (F-031): "What it is" says what each column holds ("gate current (A)", "measurement repeat no.").
- Figure panel shows the preset's canvas, frame and font after choosing a preset or opening a file.
- Axes: "Y right" column only when a column is on the right axis; colour maps use Reverse, numbers on/off,
  Step (every n-th name) and title gap, the rest greyed (U-001 audit, tools/ui_audit.py).
- Axis scales (O-016): Probability (CDF plots), 1/x (Arrhenius plots in T), ln, log2.
- Ticks... per axis (UI-01, Origin's axis dialog): direction, top/right ticks and numbers, number size and
  rotation, grid lines, first tick, custom tick positions and texts.
- Double-click the preview (UI-02): axis title, numbers, legend or a curve -> its control, highlighted.
- Legend: exact place in mm from the frame corner, border on/off, fill white / none / any colour (F-027).
- Histogram with a normal curve and "Mean / Standard deviation" box; Gauss peak fit; histogram in % (O-001).
- Box charts: one box per X value, box + points, one box per column; row number as X when none chosen (O-002).
- Annotations box: text, labelled reference lines, shaded ranges, arrows with text; kept in .ncdl (O-003).
- Colour sets: rainbow, grey + last red; any table as a heatmap; bare 0/1 matrices open as black/white maps (O-004).
- Plots > More: spline / step lines, symbol outline colour, X / Y error columns, error band, cap length (O-007..009).
- Histograms on log X use log-spaced bins (O-010, checked). Curve names readable in the Plots table (O-012).
- CI builds the exe only on request ([build] or a manual run); screenshots instead of builds (F-028).

## 0.1.0.dev9 (2026-11-23, nightly, backbone B-043 - no figure changes)
- Structure for long-term updates (PI 02:22-02:57, docs/decisions/0001): input (io) -> format 1 -> graph
  (core) -> format 2 -> output (export), joined in pipeline.py; import rule checked by tests/test_layers.py.
- Format 1 `formats/dataset.py` (DataSet + validate) and the shared vocabulary `formats/vocabulary.py`
  (quantities + terminals: gate, drain, source, body, top, bottom); columns now carry their terminal.
- Your own importers: `.py` files in `~/.ncdlplot/importers` (example `examples/importers/probe_station_csv.py`,
  shipped with the Windows program as examples_importers); broken files are reported, not fatal.
- Preset schema v1: `schema_version`, columns by meaning (`"x": {"quantity": "voltage", "terminal": "gate"}`),
  style rules by meaning (`"styles": [{"when": {...}, "set": {...}}]`); old files converted, newer refused,
  broken ones listed under the preset list with the reason.
- Saved figures / .ncdl from a newer program are refused with a message.
- docs/ARCHITECTURE.md (where each change goes); tools/snapshot.py (169 figures compared before/after).

## 0.1.0.dev8 (2026-11-23, nightly, PI round-1 feedback on the Windows build)
- F-017 Transfer plots show the gate leakage: |I_G| dashed in the I_D colour on the same axis (Keithley files and
  tables with GateI / Ig / I_G columns).
- F-018 Symbols on every measured point (no thinning).
- F-019 Figure box: values apply on Enter / arrows / Apply; a canvas smaller than the frame shrinks the frame and
  says so under the box; text outside the canvas is reported there.
- F-020 Axis From / To / Step are always editable; typing one end keeps the other automatic.
- F-021 All presets have the same canvas height (83.36 mm, the PI's Origin page); widths differ.
- F-022 Quantity column removed from the columns table.
- F-023 Light theme for the whole app (colour dialog was unreadable in Windows dark mode).
- F-024 Copy puts EMF + PNG + bitmap on the Windows clipboard (PowerPoint paste).
- F-025 Save = one .ncdl file; Export = PNG / SVG / PDF with a format choice and extensions.
- F-026 Canvas-mode layout check measures the real title positions (x title was cut).
- Windows build: Export to SVG / PDF failed in the exe (matplotlib backends not bundled) - the likely reason
  saving "did not work"; the exe self-test now checks Export SVG/PDF/PNG, .ncdl save and reading xlsx/txt/csv.

## 0.1.0.dev7 additions (2026-11-22 08:00-09:00, nightly, home chat)
- Bars and category axes (B-012): a text first column (samples, methods, datasets) gives bars; several Y columns
  are grouped side by side; long names wrap onto two lines or tilt. CSV and Excel.
- Fits (B-014): linear, exp decay, double exp (PPF), saturation, power; numpy only, deterministic; dashed line in
  the series colour; parameter box placed like a legend; R² table in Checks; preset "PPF (double-exp fit)".
- CDF and histogram plot types (B-015) for cycle-to-cycle / device-to-device variation.
- Heatmap (B-019): matrix tables (row names = column names, e.g. confusion matrix) with numbers and colour bar.
- Stacked spectra (B-013): several intensity curves are offset, named beside the curves, no y numbers.
- Legend location "curves" (B-010): names next to their own curves in free space.
- Paste cells from Excel with Ctrl+V or by dragging them (B-011). Batch export with the window's settings
  (Ctrl+B) or `ncdlplot batch files --preset NAME` (B-018).
- Excel: the data sheet is chosen automatically, sheet box when there are several (B-032).
- Detection: prefixed header units (ms, µA) kept as written (B-033); instrument terminal names 90-100 % (B-021);
  header rows whose names are numbers (0, 1, 2 ...) are read as headers; V_{RESET}-style subscripts.
- GUI: fits 1920x1080 without scrolling (B-028); table columns sized to their widgets.
- Origin-style header rows (B-036): names over units (over comments) become "Vg (V)" in CSV and Excel.
- Text files in UTF-16 or CP949; Korean headers (게이트 전압 -> V_{G}) (B-037).
- Side-by-side data sets (B-038): "Vg, Id, Vg, Id" -> each Id against the Vg on its left (was: against the first Vg).
- Clock-time columns (B-039) become elapsed seconds (text and Excel date/time cells).
- Transfer curves (B-041): on/off ratio and subthreshold swing (mV/dec) in the Checks tab.
- Long-format files with a device-name column (B-042): one series per device (names in the legend).
- One file per figure (F-016 step 1): File > Save as one file (.ncdl) keeps the spec, the whole table, the
  measured file (<= 20 MB) and a preview in one zip; open or drop it to edit again; Ctrl+S then keeps it one file.
  Exported PNGs carry the same .ncdl (step 2): drop the PNG on the window to edit the figure again.
- Error bars (B-035): a "<Y> std" / "Std" / "error" column next to a Y column draws ± bars (black over filled bars).
- CI: Windows build green (Qt teardown crash after passing tests fixed); artifact NCDLPlot-windows-nightly.

## 0.1.0.dev7 (2026-11-22, nightly, CAU work PC)
- Keithley 4200A-SCS adapter (B-016): .xls/.xlsx exports with Data / Append<n> / Cycle<n> / Settings sheets load
  with no column editing. The test setup decides X (the swept terminal; time for a list of pulse levels; pulse
  number for PMU spot means) and Y (what the setup measures, not what it forces; formula columns G / R stay
  available). Axis symbols from the terminals: FET V_{G}, I_{D}; one 2-terminal channel V, I; several channels
  V_{A}, I_{B}. 2-12 runs become one series per run ("Run 2", "Cycle 3"); more runs are drawn as one line that
  breaks between runs. Checked on all 280 PI files (samples/private, not committed).
- Right axis with runs: one right series per run (no line jumping between runs); its colour is never a run colour.
- Benchmark gallery uses synthetic files only (samples/private is skipped). Dependency: xlrd (.xls).
- Keithley run picker (B-029): the sheet box shows All runs / Latest run / Data / Append1 ... instead of the raw
  sheets (Calc and Settings hold no data); the choice is saved in the figure .json.
- Delivery without a GitHub sign-in: each self-tested build is also published as the pre-release `nightly-build`;
  `tools/fetch_build.sh` downloads it so Claude can put the zip straight into the PI's folder.
- Windows build self-test: the workflow starts the built NCDLPlot.exe (`--selftest`, window not shown), loads a
  Keithley file, writes a PNG and fails if that does not work. It found that earlier builds could not start
  ("No module named ncdlplot.gui": the editable install hid the package from PyInstaller); fixed, the exe now
  passes (213 MB folder).
- Axis titles at a fixed distance (B-009, R-AXIS-09): `title_offset_mm` puts the title baseline that far from the
  frame edge, as measured in the PI's Origin graphs (x 9.7 mm, y 9.6 mm in "Origin PI standard"); a title moves out,
  with a warning, only when wide tick labels (10^-12) need the room. New preset "Origin PI 100 x 80 page".
- File info tab (B-031): instrument settings / header lines of the loaded file; for Keithley the test name, runs,
  pulse timing and one line per terminal (forcing, start -> stop, step, compliance, dual sweep).
- F-008 part 1: `tools/origin_figs.py` measures the PI's Origin graphs inside PPT figure sets from their EMF/WMF
  previews (page, frame position/size, tick label/title/legend pt, tick length/direction). Survey of 573 graphs in
  docs/F008_origin_survey.md. New presets: "Origin PI standard" (page 108.91 x 83.36 mm, frame 74.11 x 59.65 mm at
  19.39 / 9.60 mm, 11/14 pt), "Origin PI 14 pt labels", "Origin PI square". Default unchanged (proposals P-6, P-7).

## 0.1.0.dev6 (2026-11-22, nightly)
- Presets (F-014): left-most panel; pick a preset, drop a file; 8 built-in presets (transfer log/linear, output,
  memristor I-V, pulse response, LTP/LTD, retention/endurance, Raman/PL); save current as / update / delete; user
  presets in ~/.ncdlplot/presets win over built-ins.
- Formula columns (F-013) stored in the spec; editor in the Data columns box.
- Rendered notation in the GUI (F-010); x_ x^ Greek insert buttons; editable legend text per plot.
- Line + symbols default for sweeps (F-009); |value| switch per axis (F-011); free-text quantities (F-012).

## 0.1.0.dev5 (2026-11-22, nightly)
- One-window GUI after the PI's sketch: menu bar; Figure panel (canvas, frame size and position in page mode,
  base font, frame line width/colour, tick lengths and direction); Graph panel (data columns, axes grid
  X | Y | Y right with title, scale, from/to, step, minor ticks, decimals, reverse, colour; Plots table per
  column with show, type, colour, symbol, fill, size, line, width; legend); preview with Copy / Save / Export /
  zoom; tabs Checks / Data / Templates.
- Spec: `frame` (FrameStyle), `Axis.color`; tick width follows the frame line.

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
