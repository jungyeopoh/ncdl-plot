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
- 2026-11-22 09:13 (chat): "알아서 해, 그냥." -> Claude decided the F-016 questions: (a) order .ncdl file ->
  images that carry it -> .pptx round trip -> projects -> OLE double-click later; (b) the measured file goes inside
  up to 20 MB; (c) extension .ncdl; (d) Ctrl+C images also carry the data; whether PowerPoint keeps it on paste is
  checked on Windows (insert-picture keeps it). P-6 / P-7 (default style values) are NOT changed on this basis:
  CLAUDE.md asks for explicit PI approval; asked again in the summary.
- 2026-11-23 00:28 (chat + 10 screenshots, first try of the Windows build, -> F-017..F-026): drag & drop and .ncdl open
  work; X/Y, double Y and Y right good. Problems: auto transfer without the gate leakage curve; too few symbols
  (0.5 V steps); page mode Canvas W 50 / H not applied (Apply button is fine if live is heavy); preset canvas widths
  may differ but heights should be the same; Quantity column confusing -> remove; colour dialog text invisible;
  Copy (button and File menu) does not paste into PPT; Save dialog only "Figure base name", saving does not work;
  axis From/To look locked in auto; Figure box has no apply; x title cut. Asked: can he show problems by video
  (answer: yes, mp4 into the chat or the folder). "action items first, then fix".
- 2026-11-23 02:22-02:28 (chat, long-term model -> B-043..B-045, decision record): the skeleton must be right now, while
  everything can still change. Plan: finish v1, distribute, use it, collect requests -> v2 -> v3; versions are handed
  to other users who adapt it themselves. Users mostly edit PRESETS (input presets will grow a lot); deeper users
  touch the graph module lightly; the PI collects requests and updates the graph module (new plotting techniques,
  e.g. dashed line-by-line connections, effects) and fine-tunes the output module. Input -> graph and graph -> output
  need fixed formats (hierarchy) so updates and debugging stay local. Conversation logs are kept so another
  person's Claude can add presets / features without problems. PI agreed with Claude's layered-contracts verdict
  and asked to re-think it for this model.
- 2026-11-23 18:44 (chat -> F-027, F-028, O-001..O-012): builds only when the PI asks; in between Claude updates on
  its own. Line/scatter features common in Origin and in the PI's papers must all exist: check the figure sets
  (when the PI asks) for missing functions and UI inconveniences and fix them. Legend: Origin lets you move it,
  remove its border, fill it white or another colour -> exact position (mm), border, fill (F-027). Instead of
  builds, show the changes as screenshots of the window (F-028). "Old open items: just decide" - the PI did not
  know what P-6/P-7 were; default style values stay unchanged until he picks from the before/after image.
- 2026-11-24 15:37 (chat + screenshot of the columns / axes / plots panels -> F-029, F-030, F-031): Axes: title,
  range and tick step do not change the figure; the axes part needs a lot more. Data columns X/Y fine, but what is
  "Run"? Plots: I_D and I_G per run are separate rows - wants to control them together, by run or by variable
  (like the Data columns table does for a whole column). Formula columns: later. No builds from now on unless asked.

## 2026-11-26 02:28 (chat)
- Keep finding and fixing weak spots yourself. If the PI says nothing: one wake-up every 2 hours, about 30 min of work each
  (do not use many tokens). He says "일시중지" when his session usage runs low; otherwise keep going.

## 2026-11-26 03:02 (chat)
- Loop every 4 hours instead of 2 (still about 30 min per wake-up).

## 2026-11-26 03:04 (chat) - goal of the loop
- When unsure what to do: make Origin's features possible - the features he uses to draw his figures, and Origin
  features he has not mentioned - and make every feature of our window usable. The aim is to replace Origin and make
  it easier; leave out the heavy, complex Origin plot types that make Origin big. -> BACKLOG goal line, U-001, O-013..O-028.

## 2026-11-26 14:49 (chat)
- 1/x and similar are about drawing curves - he can make such a variable and plot it quickly. Focus instead on UI:
  find where our window is weaker than Origin for editing a graph (e.g. how ticks are edited) and improve that.
  -> UI-01..UI-05 first; O-017..O-023 marked later.

## 2026-11-27 01:44 (chat)
- 일시정지. Pending wake-up (02:30) disabled. Resume when the PI says so; next item O-026 legend entries.

## 2026-12-09 15:23 (chat, -> F-032)
- The layer_current figure (four current columns, no X column) is RTN data: the current changes at every read. It came out
  as a zigzag scatter because the first column was taken as X; with no X label the columns should be plotted against
  the read number. Run more cycles.

## 2026-12-13 13:56 (chat)
- Build once so he can start using it. -> dev12 [build].

## 2026-12-18 08:28 (project 'Mem RTN Autocorelation', chat)
- "Ncdl plot loop 이거 써": make the RTN autocorrelation / AI-benefit figures with NCDL Plot. Done as six one-graph
  specs on the Origin PI standard frame (74 x 60 mm, 11 pt); gaps found -> O-029 asymmetric error bars, O-030 auto legend.

## 2026-12-22 13:37 (project 'memristor', chat)
- "Ncdl plot loop 써서 플랏해서 ppt 만들어줘" with a 26-sheet Origin data export: plot every sheet with NCDL Plot and deliver a PPT.
  Done as 40 one-graph specs on the Origin PI standard frame, two per slide at 140 %. Gap found -> O-031 legend wider than the frame.
