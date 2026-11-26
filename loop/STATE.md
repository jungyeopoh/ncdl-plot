# Loop state

- Version: 0.1.0.dev10 (rules v0.1)
- Runner: CAU work PC session (device "jungyeop", PI folder F:\_Ongoing Projects\_Claude 작업공간). The home-PC chat
  ran self-directed cycles 10-31 until 09:30 KST 2026-11-22 and then stopped (session reset). See loop/CONTROL.md.
- Storage: GitHub `jungyeopoh/ncdl-plot` (private). Loop works on `nightly`; `main` = last PI-approved state.
  Local clone `/home/claude/ncdl-plot`, backup bundle `/mnt/user-data/outputs/ncdl-plot.bundle`.
- PI files (never committed): `samples/private/FigureSet/*.pptx` (8 figure sets, 573 Origin graph objects) and
  `samples/private/RawData/**.xls` (280 Keithley 4200 exports). If the container was reset, stage them again from
  the connected folder `_General/ncdl_plot_Example` (device_stage_files) and copy into samples/private/.
- Gates: 165 tests pass (incl. tests/test_layers.py import rule); tools/snapshot.py for refactors; (incl. headless GUI, private Keithley check when samples/private exists); bench 28/28 clean;
  Windows build: tests green; exe self-test (CAU) found builds before 2b21360 missed ncdlplot.gui; fixed 09:12,
  use artifacts from 2b21360 or later.
- Fonts here: Liberation Sans Bold (Arial not installed in the workspace; Windows PCs have Arial).

## Done today by the home chat (cycles 10-31)
Bars + category axis (B-012), fits incl. PPF double exp (B-014), CDF/histogram (B-015), heatmap (B-019), stacked
spectra (B-013), names at the curves (B-010), paste from Excel (B-011), batch export (B-018), Excel sheet pick
(B-032), error bars + "Y error" role (B-035), Origin header rows (B-036), UTF-16/CP949 + Korean headers (B-037),
side-by-side XY pairs fix (B-038), clock times (B-039), transfer on/off + SS (B-041), device-name series (B-042), unit and confidence fixes (B-021, B-033, B-034), 1080p (B-028),
CI fix, Korean manual. B-024 dropped (PI adds arrows in PPT). Default style values unchanged.

- Loop PAUSED 09:34 (PI trying the Windows build). Delivery (PI 23:05, no GitHub sign-in): tools/fetch_build.sh pulls the
  `nightly-build` release zip -> SendUserFile -> device_commit_files into F:\_Ongoing Projects\_Claude 작업공간\NCDLPlot_build\.
  Delivered 23:12: NCDLPlot-windows-nightly-979e11a.zip (99.7 MB, testzip ok). The Actions artifact zip he downloaded would not open.

- 2026-11-23 (CAU-8): PI tried the build and sent round-1 feedback; F-017..F-026 fixed (see CHANGELOG dev8), new build
  NCDLPlot-windows-nightly-0f2dbf2.zip (101 MB, exe self-test: export SVG/PDF/PNG, .ncdl, clipboard EMF+PNG, xlsx/txt/csv)
  delivered to NCDLPlot_build. Loop stays PAUSED; Claude works on PI feedback directly in the chat.

- 2026-11-23 03:00-04:10 (CAU-9): backbone B-043 done (docs/ARCHITECTURE.md, docs/decisions/0001). PI agreed the
  long-term model (users edit presets, PI evolves graph/output) and said to proceed without waiting for replies.
- 04:00 (CAU-10): B-044 (format files, user folder) and B-045 (EXTENDING.md, packaging/CLAUDE.user.md, preset gallery)
  done; build 42116d7 delivered (NCDLPlot-windows-nightly-42116d7.zip). Open PI questions: B-046 legend placement.

- 2026-11-23/24 (CAU-11, CAU-12): legend F-027, Origin parity O-001..O-004, O-007..O-010, O-012 done; build
  NCDLPlot-windows-nightly-3e6af74.zip delivered on request. Open: O-005 multi-peak fit, O-006 top X axis, O-011 insets;
  PI picks P-6 / P-7 / P-8 (default size, ticks, legend border).

## Next 3
1. B-044 rest (column-map JSON for simple CSVs, effect/exporter registries), then B-045 hand-over docs;
   PI checks of round 1 (PPT paste of Copy, figure box, presets height); F-008 part 2 (CAU): per-recipe Origin templates, title gaps (R-AXIS-09), BOS 100x80 family; PI decisions P-6, P-7.
2. B-030 endurance / pulse-read recipes (CAU).
3. PI checks: run the Windows build (B-017), PPT paste size (B-027), weekly review nightly -> main.
4. F-016 (one file per figure): PI delegated the choices (09:13). Step 1 .ncdl done (ncdlplot/io/bundle.py);
   step 2 done for PNG (Session.export embeds the .ncdl; dropping the PNG re-opens it); left: SVG, clipboard copy; step 3: .pptx round trip (find NCDL images in ppt/media, edit, write a
   new .pptx with the image replaced); step 4: projects with several figures.

- 2026-11-24 17:10 (CAU-13): PI UI round 2 (15:37) done: F-029 axes, F-030 change together, F-031 column meanings.
  No builds unless the PI asks (15:37). Open: P-6/P-7/P-8 await PI pick; formula columns later (PI); O-005, O-006, O-011.
- 2026-11-26 02:28: PI asked for self-directed fixes every 2 h (~30 min, few tokens) until he says 일시중지; wake-ups by send_later "NCDL Plot loop wake-up".
- 2026-11-26 03:02: interval changed to 4 h (PI). Next wake-up 06:30 KST.
- 2026-11-26 06:55 (CAU-15): U-001 started (tools/ui_audit.py); colour maps fixed. Plan doc has the loop goal. Next wake-up 10:30 KST.
- 2026-11-26 10:55 (CAU-16): U-001 done; O-016 probability axis done (reciprocal/ln/log2 next). Next wake-up 14:30 KST.
- 2026-11-26 14:50 (CAU-17): O-016 done (probability, 1/x, ln, log2). Next: O-021. Next wake-up 18:30 KST.
- 2026-11-26 18:55 (CAU-18): UI-01 done (Ticks dialog). Next: UI-02 click the preview to edit. Next wake-up 22:30 KST.
- 2026-11-26 22:55 (CAU-19): UI-02 done. Next: O-026 legend entries, UI-04 text helper. Next wake-up 02:30 KST.
- 2026-11-27 01:44: paused by the PI; wake-up trig_01FfRH8MWx32QrZftQkQhuii disabled. On resume: O-026, then UI-04 rest, UI-05, UI-03.
