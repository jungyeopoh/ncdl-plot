# PI feedback inbox

One line per item, figure name first. Claude moves each line to the backlog as F-### at the next wake-up
and answers by ID in the report. (Writing in the chat works the same way.)

Example:
- [auto_transfer_keithley_like] I_G line should be dashed and grey
- [all] legend without frame

## New
- 2026-11-22 07:07 (chat, moved to backlog F-001..F-008): one-window GUI per sketch docs/pi_ui_sketch_2026-11-22.png;
  figure panel (canvas size, frame size + position, frame line width/colour); axis panel (log/linear, from/to,
  major increment, minor count, tick length; tick width = frame width); Origin-like per-column plot control
  (show/hide, scatter/line/line+symbol, colour, symbol...); clipboard copy + save buttons with shortcuts;
  arrows not needed (PPT); dual-Y: left/right colours and separate ticks later; most Origin graph features.
- 2026-11-22 07:38 (chat, moved to backlog F-009..F-015): transistor transfer/output examples good, but default
  should be line + symbols; plot names/titles should show sub/superscripts and Greek (not raw notation) without
  getting heavy; |y| (absolute value) on/off per axis; quantity must not be a fixed list (derived quantities
  from arithmetic on columns); presets: a left-side list of named presets (Transfer, Output, ...), pick one,
  drop an Excel file, curve appears; preset folder, save/update presets; presets from raw data + a target figure.
- 2026-11-22 09:00 (chat, -> F-016, design first): like Origin (Ctrl+J into PPT, double-click to edit), saving should
  keep the image and the figure's information together: all data (e.g. measured 1-5 V but shown 2-3 V; 5 curves
  but 3 drawn), in one file, not many small files. Two save options: image only, image + data file. Later: projects
  that open many figure windows at once (Origin project). For now keep working; when idle, draft how to do it with
  the PI and make it concrete together.
