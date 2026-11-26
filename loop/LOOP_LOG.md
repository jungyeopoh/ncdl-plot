# Loop log (newest last)

| When (KST) | Cycle | Item | Result | Gates | Notes |
|---|---|---|---|---|---|
| 2026-11-22 06:10 | 1 | B-001 core engine | committed | 24 tests | R7a c-f: mean diff 1.1-2.2/255, <1.2% pixels off vs expected |
| 2026-11-22 06:40 | 2 | B-003 detection + B-002 bench | committed | 39 tests, bench 16/16 | self-review fixed: units for Keithley names, multi-Y title, tight Raman range, LTP/LTD symbols, cm^-1 glyph |
| 2026-11-22 06:31 | - | GitHub connected | pushed main + nightly | - | jungyeopoh/ncdl-plot (private) |
| 2026-11-22 06:55 | 3 | B-004 GUI v0 | committed | 44 tests, bench 16/16 | column panel dropdowns; 'X is current' moves old X to Y; one quantity per axis (+note); Fit/100% zoom; self-review found and fixed the empty-Y case |
| 2026-11-22 07:00 | 4 | B-007 ranges | committed | 45 tests, bench 16/16 | pulse 0-160 -> 0-175; LTP/retention edge symbols whole; log decade ends kept (rule-conform) |
| 2026-11-22 07:10 | 5 | B-006 sweep arrows | committed | 46 tests, bench 16/16 | self-review caught 2 wrong-direction arrows (noise, reset jump) -> median step direction |
| 2026-11-22 07:15 | 6 | B-005 right axis + F-006 arrows off | committed | 47 tests, bench 16/16 | pulse V on red right axis; review fixed legend-over-pulses and right data covering left data |
| 2026-11-22 07:45 | 7 | F-001..F-005 one-window GUI | committed | 48 tests, bench 16/16 | review fixed: plots table below the fold, cut-off columns, table stretch, group gaps |
| 2026-11-22 07:55 | 8 | F-009..F-014 PI feedback batch | committed | 56 tests, bench 16/16 | line+symbol default, |value|, free quantities, formulas, rendered notation, presets panel; review fixed stale preset snapshot |
| 2026-11-22 08:10 | 9 | B-025 undo/redo, B-026 re-open figure, F-007 check | committed | 60 tests, bench 16/16 | self-directed |
| 2026-11-22 07:28 | - | handoff to work PC (CAU office) | old wake-up disabled; repo cloned (nightly) | 48 tests | 8 PPT figure sets + 280 Keithley .xls copied to samples/private (git-ignored) |
| 2026-11-22 07:50 | CAU-1 | B-016 Keithley 4200 adapter | committed | 55 tests, bench 19/19 | 280/280 PI files load; X from the setup (sweep master / time / pulse number); review fixed: right series jumping between runs, right axis red next to red run, reservoir list sweep as X, endurance cycles as X |
| 2026-11-22 08:00 | 10 | B-017 Windows build workflow + manual | committed | 60 tests | build queued on GitHub Actions |
| 2026-11-22 08:05 | 11 | B-032 generic workbook sheets | committed | 62 tests, bench 17/17 | generic multi-sheet xlsx (synthetic) |
| 2026-11-22 08:04 | 12 | CI: Windows run failed after all tests passed (Qt teardown) | committed | 68 tests | hard exit with pytest's status when NCDL_HARD_EXIT=1 |
| 2026-11-22 08:09 | 13 | B-012 category X + bars | committed | 73 tests, bench 22/22 | CSV/Excel "name, value" tables -> bars; grouped bars; long names wrapped; GUI type "Bar" |
| 2026-11-22 08:15 | CAU-2 | F-008 part 1: Origin survey + template presets | committed | 70 tests, bench 19/19 | 502/573 graphs measured; standard page 108.9x83.4, frame 74.1x59.65 @19.4/9.6, 11/14 pt; replica vs preset checked side by side; P-6/P-7 for PI |
| 2026-11-22 08:15 | 14 | B-014 fits | committed | 83 tests, bench 23/23 | PPF double-exp recovers τ within 5% on noisy synthetic data; GUI Fit column; table columns sized to their widgets |
| 2026-11-22 08:18 | 15 | B-015 CDF / histogram | committed | 88 tests, bench 24/24 | V_{SET}/V_{RESET} distributions from a cycle table; V_{RESET} symbol fixed (5-letter subscripts) |
| 2026-11-22 08:19 | 16 | B-018 batch export | committed | 91 tests, bench 24/24 | GUI Ctrl+B uses the window's current settings as the recipe; CLI 'batch'; same frame checked from the SVGs |
| 2026-11-22 08:21 | 17 | B-028 1080p check, B-033 header units kept | committed | 91 tests, bench 24/24 | load+render 230-520 ms, edit 220 ms |
| 2026-11-22 08:24 | 18 | B-019 heatmap | committed | 93 tests, bench 25/25 | confusion matrix from CSV; loader fix: header '<text>, 0, 1, 2...' was read as data and crashed |
| 2026-11-22 08:25 | 19 | B-011 paste from Excel | committed | 94 tests | Ctrl+V / dropped cells -> plot; B-004 and B-017 status rows corrected (CI green) |
| 2026-11-22 08:27 | 20 | B-013 stacked spectra | committed | 96 tests, bench 26/26 | names beside the curves (R-TEXT-03 for stacks), multi-sample spectra titled Intensity (a.u.) |
| 2026-11-22 08:35 | CAU-3 | B-029 Keithley run picker | committed | 97 tests, bench 25/25 | GUI screenshot checked (combo next to file name); 280/280 PI files still load |
| 2026-11-22 08:29 | 21 | B-010 names at the curves | committed | 98 tests, bench 26/26 | free-spot search above/below each curve; B-024 dropped per PI |
| 2026-11-22 08:31 | 22 | B-021 instrument names confidence | committed | 101 tests | GateV/DrainI/Vg/Id 40-60 % -> 90-100 % |
| 2026-11-22 08:32 | 23 | docs: Korean manual (new plot types, paste, batch), shortcuts help, CHANGELOG | committed | 101 tests | - |
| 2026-11-22 08:45 | CAU-4 | B-031 Keithley settings in a File info tab | committed | 101 tests, bench 26/26 | checked on 3 real files (FET, PMU, current sweep); screenshot of the tab |
| 2026-11-22 08:35 | 24 | B-035 error bars, B-034 loader | committed | 102 tests, bench 28/28 | self-found item: error columns were plotted as extra Y curves |
| 2026-11-22 08:37 | 25 | B-035 GUI role 'Y error (±)' | committed | 105 tests | presets no longer take std columns as Y |
| 2026-11-22 08:38 | 26 | B-036 Origin header rows | committed | 106 tests, bench 28/28 | before: the units row became the column names |
| 2026-11-22 08:39 | 27 | B-037 encodings + Korean headers | committed | 109 tests, bench 28/28 | UTF-16 files used to fail with 'no numeric table' |
| 2026-11-22 08:41 | 28 | B-038 side-by-side XY pairs | committed | 110 tests, bench 28/28 | correctness fix: no Y is drawn against another data set's X; duplicate names numbered #1, #2 |
| 2026-11-22 08:42 | 29 | B-039 clock-time columns | committed | 111 tests, bench 28/28 | before: timestamps became 1000 category names or were dropped |
| 2026-11-22 08:43 | 30 | fit box: only the quoted numbers (τ; τ1, τ2; slope) | committed | 111 tests | full parameter set stays in Checks |
| 2026-11-22 08:44 | 31 | heatmap cells: counts / row % / % of all in the GUI | committed | 111 tests | - |
| 2026-11-22 08:49 | 32 | GUI smoke test of all 20 synthetic files (load, log toggle, undo) | committed | 112 tests | heatmap info note no longer shown as a warning; loads 0.3-1.2 s incl. 3 renders |
| 2026-11-22 09:05 | CAU-5 | B-009 fixed title distance + F-008 title baselines, 100x80 preset | committed | 114 tests, bench 28/28 | Origin x/y title baselines 9.7/9.6 mm reproduced to 0.1 mm; log y labels push the y title out (warning); side-by-side with the Origin replica checked |
| 2026-11-22 08:51 | 33 | B-041 on/off and SS in Checks | committed | 113 tests, bench 28/28 | memristor I-V excluded (not a gate sweep) |
| 2026-11-22 08:54 | 34 | B-042 device names as series | committed | 117 tests, bench 28/28 | repeated names = Series by; unique names = category axis |
| 2026-11-22 08:55 | 35 | B-039 guard: device IDs (1-2, 3-1) are not dates; README | committed | 118 tests | - |
| 2026-11-22 08:57 | 36 | B-038 follow-up: repeated CSV headers ('Vg (V).1') keep their unit and pair correctly | committed | 118 tests, bench 28/28 | found by re-checking my own B-038 with CSV instead of Excel |
| 2026-11-22 08:58 | 37 | GUI: stale quantity combos showed under new ones after loading another file | committed | 118 tests | found in screenshot review |
| 2026-11-22 08:59 | 38 | save + re-open check of fits, heatmap, error bars, stacks, CDF; data path stored absolute | committed | 119 tests | a figure opened from a relative path could not be re-opened |
| 2026-11-22 09:00 | CAU-6 | Windows build self-test (PI wants to try the program after 09:30) | committed | local selftest OK | workflow runs the built exe off screen on a Keithley file; artifact download from the workspace is blocked (blob storage), PI downloads from GitHub |
| 2026-11-22 09:00 | 39 | GUI: heatmap view says how to switch to curves | committed | 119 tests, bench 28/28 | found in screenshot review (roles table looked active in heatmap view) |
| 2026-11-22 09:03 | 40 | F-016 design draft (PI idea 09:00): one file per figure, image carrying the data, PPT round trip, projects | plan doc + backlog | - | prototype only (not committed): PNG +10 % with spec, full table and original file inside |
| 2026-11-22 09:06 | 41 | presets keep CDF / histogram type, bins, bar width; pyflakes cleanup | committed | 121 tests | a saved 'Vset CDF' preset re-opened as a plain scatter before |
| 2026-11-22 09:13 | 42 | wrap-up: report/state note that exe builds before 2b21360 lacked ncdlplot.gui (CAU self-test found and fixed it) | committed | 120 tests | home runner ends; CAU continues |
| 2026-11-22 09:15 | 43 | F-016 step 1: .ncdl one-file figures (save, open, drop, Ctrl+S) | committed | 128 tests, bench 28/28 | PI delegated the design choices at 09:13 |
| 2026-11-22 09:15 | CAU-7 | Windows exe did not start (ncdlplot missing from the bundle) | committed | Actions self-test OK, 213 MB | found by the new self-test; non-editable install + --paths . ; hung runs of the old step cancelled |
| 2026-11-22 09:17 | 44 | F-016 step 2 (PNG): exported PNG carries the .ncdl; drop PNG to re-open | committed | 129 tests, bench 28/28 | 600 dpi kept |
| 2026-11-22 09:34 | - | loop paused; Windows build handed to the PI | - | Actions run 44966423106 (373d398) self-test ok, 213 MB | PI asked 08:57: build after 09:30 and stop |
| 2026-11-22 23:10 | - | delivery without GitHub sign-in (PI 23:05) | committed | - | workflow publishes the self-tested zip as release nightly-build; tools/fetch_build.sh pulls it; Claude drops it in the PI folder and the chat |
| 2026-11-22 23:12 | - | build 979e11a delivered to the PI folder NCDLPlot_build (99.7 MB, zip verified) | - | Actions self-test ok | the Actions artifact zip the PI downloaded did not open in Bandizip |
| 2026-11-23 01:40 | CAU-8 | PI round-1 feedback F-017..F-026 (gate leakage, every-point symbols, figure box apply, axis fields, preset height, Quantity column, colour dialog, PPT copy, save/export dialogs, title cut) | committed | 131 tests, bench 28/28 | canvas-mode clipping check measured stale label positions until a draw was added |
| 2026-11-23 01:58 | CAU-8b | exe Export SVG/PDF failed (backend_svg/backend_pdf not bundled) | committed | exe self-test checks export, .ncdl, xlsx/txt/csv | found by the exe self-test log: "No module named matplotlib.backends.backend_svg"; F-025 "save does not work" |
| 2026-11-23 02:05 | - | build 0f2dbf2 delivered to the PI folder NCDLPlot_build (101 MB, zip verified) | - | Actions run 45040994269 self-test ok | round-1 fixes; earlier exes could not export SVG/PDF |
| 2026-11-23 04:10 | CAU-9 | B-043 backbone (PI 02:57: proceed): layers + format 1 + importers + preset v1 + version checks + docs | committed (6 commits) | 165 tests, bench 28/28, snapshot 169/169 identical, layer test | renderer no longer reads files; detect split in io/columns + core/auto; F-017 look defined once |
| 2026-11-23 04:00 | CAU-10 | B-044 format files + Open my folder; B-045 EXTENDING.md, CLAUDE.user.md, preset gallery; \r\r\n reader fix | committed | 167 tests, snapshot 169 identical, Actions run 45056503685 self-test ok (user importer in the exe) | build 42116d7 delivered to NCDLPlot_build (101 MB) |
| 2026-11-24 15:40 | CAU-12 | O-007/008/009 (spline/step, symbol outline, x errors, band, caps), O-010 checked; build 0.1.0.dev10 on PI request | committed | 191 tests, bench 32/32, snapshot 173 identical; Actions 45340086307 self-test ok | Windows test step: Qt crash at process end after all tests passed -> result read from pytest summary; zip 3e6af74 delivered to NCDLPlot_build |
| 2026-11-24 17:10 | CAU-13 | PI 15:37 UI round 2: F-029 axes (apply while typing, red wrong numbers, grid follows presets/files, one end automatic, log step = decades, number formats, numbers on/off, title gap), F-030 change together (row / column / run / all), F-031 'What it is' column; Figure panel shows the preset size | committed | 195 tests, bench 32/32, snapshot 173 pixel-identical (spec hashes changed: Axis.format) | no build (PI: builds only on request); screenshots sent |
| 2026-11-26 02:45 | CAU-14 | self-found: Axes grid kept an empty, disabled 'Y right' column that squeezed X and Y; now shown only when a column is on the right axis. B-040 closed (done by F-029). Loop set to every 2 h, ~30 min (PI 02:28) | committed | 196 tests, bench 32/32 | GUI only, figures unchanged |
| 2026-11-26 06:50 | CAU-15 | U-001 UI audit (tools/ui_audit.py): transfer + LRS/HRS files: every panel and Plots-table control changes the figure. Colour maps ignored the Axes grid: now Reverse, numbers on/off, Step (= every n-th name) and title gap work; Scale/From/To/format/decimals/minor/|value| greyed with 'not used for colour maps' | committed | 197 tests, bench 32/32, snapshot 0 pixel changes | left: 'show as colour map' off on a bare 0/1 matrix does nothing |
| 2026-11-26 10:55 | CAU-16 | U-001 done: right-axis column and histogram clean; turning 'heatmap (whole table)' off on a bare matrix now plots each column (was: nothing). O-016: Probability Y axis (Origin normal probability scale, numpy-only quantiles; 1-10-50-90-99 labels on wide ranges); CDF/histogram keep the user's Y scale | committed | 201 tests, bench 32/32, snapshot 0 pixel changes | screenshot sent |
| 2026-11-26 14:50 | CAU-17 | O-016 done: 1/x axis (positions by 1/x, numbers in x: Arrhenius plots in T; crowded labels thinned to minor ticks; data across zero -> linear + warning), ln (e^n labels) and log2 axes | committed | 204 tests, bench 32/32, snapshot 0 pixel changes | next O-021 (derivative / normalize per curve) |
| 2026-11-26 18:55 | CAU-18 | UI-01: 'Ticks...' button per axis (Origin axis dialog): direction, ticks / numbers on top or right, number size and rotation, grid lines, first tick, custom tick positions and texts; button shows what is set; kept through undo / re-open | committed | 205 tests, bench 32/32, snapshot 0 pixel changes (spec hashes: new Axis fields) | screenshot sent |
