# Loop state

- Version: 0.1.0.dev7 (rules v0.1)
- Runner: CAU work PC session (device "jungyeop", PI folder F:\_Ongoing Projects\_Claude 작업공간). See loop/CONTROL.md.
- Storage: GitHub `jungyeopoh/ncdl-plot` (private). Loop works on `nightly`; `main` = last PI-approved state.
  Local clone `/home/claude/ncdl-plot`, backup bundle `/mnt/user-data/outputs/ncdl-plot.bundle`.
- PI files (never committed): `samples/private/FigureSet/*.pptx` (8 figure sets, 573 Origin graph objects) and
  `samples/private/RawData/**.xls` (280 Keithley 4200 exports). If the container was reset, stage them again from
  the connected folder `_General/ncdl_plot_Example` (device_stage_files) and copy into samples/private/.
- Gates: 97 tests pass (incl. headless GUI, private Keithley check when samples/private exists); bench 25/25 clean.
- Fonts here: Liberation Sans Bold (Arial not installed in the workspace; Windows PCs have Arial).

## Next 3
1. F-008 part 2: per-recipe Origin templates (transfer/I-V/pulse with the PI frame), title gaps (R-AXIS-09),
   BOS 100x80 family; wait for PI on P-6 (default = Origin PI standard) and P-7 (tick lengths).
2. B-030 endurance / pulse-read recipes; B-031 Keithley settings in the Data tab.
3. F-007 dual-Y per-side ticks; B-026 open/save figure .json; B-025 undo/redo.
