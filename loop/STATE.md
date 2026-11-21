# Loop state

- Version: 0.1.0.dev7 (rules v0.1)
- Runner: CAU work PC session (device "jungyeop", PI folder F:\_Ongoing Projects\_Claude 작업공간). See loop/CONTROL.md.
- Storage: GitHub `jungyeopoh/ncdl-plot` (private). Loop works on `nightly`; `main` = last PI-approved state.
  Local clone `/home/claude/ncdl-plot`, backup bundle `/mnt/user-data/outputs/ncdl-plot.bundle`.
- PI files (never committed): `samples/private/FigureSet/*.pptx` (8 figure sets, 573 Origin graph objects) and
  `samples/private/RawData/**.xls` (280 Keithley 4200 exports). If the container was reset, stage them again from
  the connected folder `_General/ncdl_plot_Example` (device_stage_files) and copy into samples/private/.
- Gates: 61 tests pass (incl. headless GUI, private Keithley check when samples/private exists); bench 19/19 clean.
- Fonts here: Liberation Sans Bold (Arial not installed in the workspace; Windows PCs have Arial).

## Next 3
1. F-008 templates from the PI's Origin figures: parse the EMF/WMF previews of the Origin95.Graph objects
   (page size, layer frame mm, tick/title font pt, line widths; PPT display scale) -> template set + PROPOSALS.
2. F-014 preset library panel (uses the F-008 templates); B-029 Keithley run picker.
3. F-007 dual-Y per-side ticks; B-026 open/save figure .json; B-025 undo/redo.
