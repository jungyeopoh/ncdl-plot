# Backlog

Status: todo | doing | done | blocked | needs-PI. Priority P0 > P1 > P2. F-### = PI feedback (always first).

| ID | P | Item | Done when | Status |
|---|---|---|---|---|
| F-001 | P0 | One-window GUI per PI sketch (docs/pi_ui_sketch_2026-11-22.png): menu bar; left-top Figure panel; left-bottom Graph panel (axes + per-column plots); right preview with Copy/Save buttons; right-bottom tabs (checks, data preview, templates) | screenshot matches sketch layout; all controls edit the spec | done (cycle 7): layout per sketch; screenshots benchmarks/out/gui_*.png |
| F-002 | P0 | Figure geometry: canvas W x H, frame W x H and position (left/top mm) in page mode; frame-fixed mode keeps auto canvas | both modes from the panel; frame +-0.1 mm | done (cycle 7): frame-fixed / page-fixed modes in Figure panel |
| F-003 | P0 | Frame line width + colour; tick length major/minor, tick width linked to frame width; minor count per axis; tick direction | per-figure overrides in spec (defaults unchanged) | done (cycle 7): FrameStyle in spec; tick width = frame width; per-axis colour |
| F-004 | P0 | Per-column plot control (Origin Plot Details): show/hide, scatter/line/line+symbol, colour, symbol, size, edge width, fill, line style/width, left/right axis | each column editable; saved in spec | done (cycle 7): Plots table (show, type, colour, symbol, fill, size, line, width) |
| F-005 | P0 | Clipboard copy (Ctrl+C) and Save (Ctrl+S) buttons on the preview; check how PowerPoint sizes pasted images | paste into PPT keeps physical size (document the method) | done (cycle 7): Copy (PNG 600 dpi + SVG) / Save / Export; PI to check PowerPoint paste size |
| F-006 | P0 | Sweep arrows off by default (PI adds arrows in PPT); keep as option | auto_spec never adds arrows | done (cycle 6) |
| F-007 | P1 | Dual Y: left/right axis colours and separate tick settings per side | Y-right axis box in Graph panel | done (cycle 9): Y right has its own range, step, minor, colour, scale, |value| (test) |
| F-008 | P0 | Optimal frame size/position from PI's Origin figures in the PPT figure sets -> default templates (canvas, frame size + position, font sizes) | template set + PROPOSALS entry with before/after | doing: part 1 done (CAU-2): survey of 573 Origin graphs (docs/F008_origin_survey.md), presets Origin PI standard / 14 pt / square, P-6/P-7 waiting; part 2: per-recipe templates (frame offset with long tick labels, R-AXIS-09 title gaps), BOS 100x80 family |
| F-009 | P0 | Default plot type for measured sweeps = line + symbols (symbols thinned to ~20 per curve) | transistor examples show line+symbol | done: voltage sweeps line+symbol (~20 symbols), pulse/cycle symbols, spectra/time lines |
| F-010 | P0 | Notation shown rendered in the GUI: plot names (sub/superscript, Greek), title previews, insert buttons x_ x^ and Greek | Plots table shows V<sub>G</sub>; titles preview | done: Plots names rendered (editable legend text), 'Shown as' row, x_ x^ Greek buttons |
| F-011 | P0 | Absolute value on/off per axis (|y|, also |x|) in the axes grid | toggle changes all series on that axis | done: Axis.absolute (auto / on / off) in axes grid for X, Y, Y right |
| F-012 | P0 | Quantity is free text (editable list + custom), not a fixed set | custom quantity accepted, one axis per quantity | done: editable quantity combo; unknown names kept as custom quantities |
| F-013 | P0 | Formula columns (Origin "Set column values"): new column from an expression of other columns (V/I, abs, log10, gradient) saved in the spec | derived column plots and re-renders from json | done: io/formulas.py; DataSource.formulas; GUI 'f(x) Formula columns...' (name = expr per line) |
| F-014 | P0 | Preset library: left-most panel listing named presets (built-in + user folder); pick a preset, drop a file, figure appears; save as / update presets | Transfer preset + Keithley-like file -> finished figure in one step | done: core/preset.py, 8 built-in presets, left Presets panel (pick, save as, update, delete, open folder); roles by quantity; styles by index |
| F-015 | P1 | Presets from the PI's raw data + target figure: Claude builds them in chat from the PPT figure sets (program itself stays AI-free) | presets folder filled from figure sets | needs-PI (files) |
| B-001 | P0 | Spec, theme (rules v0.1), renderer, layout, export, CLI | R7a c-f reproduced from specs only | done |
| B-002 | P0 | Gate checks + benchmark gallery | pytest + tools/bench.py run in every cycle | done |
| B-003 | P0 | Column detection v1 + `ncdlplot quick` | synthetic + R7a files get right X/Y/scale/titles | done |
| B-004 | P0 | GUI v0 (PySide6): drag-drop file, column panel (quantity/role dropdowns, X<->Y swap), live preview, quick bar (log x/y, abs y, ranges), save figure + json | headless screenshot test; preview == export | done (cycles 3-9; status row was stale) |
| B-005 | P1 | Right y-axis for a second quantity (pulse V vs t, Vth + on/off) | pulse_response shows V on right axis | done (cycle 6): twin axis, auto y2 for one other quantity, coloured axes, primary data on top, no redundant legend |
| B-006 | P1 | Sweep-direction arrows for round-trip sweeps (transfer, memristor I-V) | arrows auto on round_trip X | done (cycle 5): arrowheads per leg (0 V-start sweeps split at 0 V), median direction so noise/jumps cannot flip them |
| B-007 | P1 | Auto range: tight log decades (retention 1e2-1e7 now); data running along the frame line (pulse peaks, V_G = 3 V in transfer swap) | retention 1e2-1e7 -> 1e2/1e3..1e6/1e7 per data; pulse peaks clear | done (cycle 4): y headroom when a curve hits a nice end (not at 0); edge symbols drawn whole, outside ones dropped. Log ends stay at decades per R-AXIS-04/05 |
| B-008 | P1 | Recipes as templates + recipe picker (transfer_dual_sweep, output_family, memristor_iv_cycles, pulse_response_family, ltp_ltd, retention_endurance, accuracy_epoch) | each recipe has a gallery figure | superseded by F-014 presets |
| B-009 | P1 | R-AXIS-09: frame-to-title distance constant across figures of one template | two figures, title offset equal +-0.1 mm | todo |
| B-010 | P1 | Curve-name labels (R-TEXT-03) placed at line ends in free space | no overlap warnings | todo |
| B-011 | P1 | Paste from Excel, per-column multipliers (A -> uA) in GUI | paste test | done (home): Ctrl+V or dragging cells plots them, pasted table kept in ~/.ncdlplot/pasted; multipliers: automatic prefix + formula columns cover it |
| B-012 | P1 | Categorical x + bars (4-bit states, accuracy comparison) | reservoir_states_4bit gallery | done (home): text X column -> category axis, grouped bars, wrap/tilt long names; 4-bit "0101" names still read as numbers |
| B-013 | P1 | Offset stacking for spectra/traces; hide y ticks (a.u.) | spectra_stack gallery | done (home): several intensity spectra stack automatically, names beside the curves, no y ticks, tight range; "stack curves" checkbox for any figure |
| B-014 | P1 | Fits: linear, exp, double exp (PPF), saturation; parameter table | ppf_fit gallery | done (home): numpy-only fits (linear, exp, 2-exp, saturation, power), dashed line, parameter box placed like a legend, Fit column + Checks table, PPF preset |
| B-015 | P1 | CDF / histogram for device-to-device variation | cdf_variation gallery | done (home): plot type CDF or Histogram per curve; X takes the Y quantity, Y = cumulative probability (0-100 %) or count; log bins on log X |
| B-016 | P0 | Instrument adapters: Keithley 4200A-SCS, lab SMU script output, Keysight B1500 | real sample files load with no column editing | done (cycle 8): Keithley 4200 xls/xlsx, 280/280 PI files; SMU script / B1500 wait for samples |
| B-017 | P1 | Windows executable (PyInstaller) + user manual (PPT 100% check) | runs on a PC without Python | needs-PI: Windows build green on GitHub Actions (artifact NCDLPlot-windows-nightly); PI to run it and check PPT paste size |
| B-018 | P2 | Batch export: one template, many data files | 3 files -> 3 figures same frame | done (home): File > Batch export with current settings (Ctrl+B), `ncdlplot batch files --preset`; bad files reported, rest written |
| B-019 | P2 | Heatmap (confusion matrix) | gallery figure | done (home): matrix tables (row names = column names) open as a heatmap with numbers and colour bar; spec option normalize row/all; header rows of number-like names read as headers |
| B-020 | P1 | Figure-by-figure audit of the 5 first-author papers -> recipe list | audit table in plan doc | needs-PI (PDFs) |
| B-021 | P2 | Higher detection confidence for known instrument column names (GateV, DrainI: shown as 40-60%) | Keithley names >= 90% | todo |
| B-022 | P1 | GUI: per-series style editing (colour, symbol, line) and legend position drag | edit one series, preview updates | done (cycle 7, = F-004) |
| B-023 | P1 | GUI: save/load figure .json (template reuse on new data) | template applied to second file, same frame | done (cycle 7): Templates tab (size, frame, legend, axis style) |
| B-024 | P2 | Optional leg numbers (1-4) next to memristor arrows; arrow on/off in GUI | toggle in series panel | todo |
| B-025 | P1 | GUI: undo/redo of spec edits; remember last folder and window layout | Ctrl+Z works | done (cycle 9): Ctrl+Z / Ctrl+Y, 50 steps, spin-box bursts merged |
| B-026 | P1 | GUI: open/save figure .json (re-edit a saved figure) from File menu | round trip | done (cycle 9): File > Open figure (.json) / drop a .json; texts, shades kept until roles change |
| B-027 | P2 | Clipboard: EMF/vector paste for PowerPoint on Windows if PNG paste size is wrong | PI check | todo |
| B-028 | P2 | Left panel fits 1080p without scrolling (legend row now just below the fold) | screenshot at 1920x1080 | done (home): no scrolling at 1920x1010; long preset names elided with tooltip; Role column wider |
| B-029 | P1 | GUI: run picker for Keithley files (all runs / one Append or Cycle sheet; first/last N) | pick Run 3 only, preview updates | done (CAU-3): sheet box lists All runs / Latest run / each run; choice saved in the spec |
| B-030 | P1 | Recipes from Keithley tests: endurance (HRS/LRS vs cycle from alternating reads), pulse read (I vs pulse number, sign) | gallery figure from synthetic look-alike | todo |
| B-031 | P2 | Keithley Settings in the figure notes (compliance, sweep step, drain bias) for the Data tab | shown in Data tab | todo |
| B-032 | P1 | Generic Excel: data sheet chosen automatically (Settings/Calc skipped), sheet selector in the GUI (Keithley files keep going through the Keithley adapter) | multisheet_like.xlsx -> Run1 | done (home cycle 11) |
| B-033 | P2 | Units: a prefixed header unit (ms, µA, kΩ) is kept as written unless the values are extreme; SI base units still get the best prefix | ppf.csv -> "Pulse Interval (ms)" | done (home) |
