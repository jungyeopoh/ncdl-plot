# F-008 survey: the PI's Origin graphs in the PPT figure sets

Measured 2026-11-22 on the CAU work PC from 8 figure-set PPTs (2022-2027 papers): 573 Origin graph objects
(Origin95.Graph / Origin50.Graph OLE objects), 502 with a detectable layer frame (512 layers). The rest are 3D
graphs, images or graphs without numeric tick labels. Tool: `tools/origin_figs.py` (reads the EMF/WMF preview that
PowerPoint keeps for each Origin object; no Origin needed). The PPTs stay in `samples/private/` and are never
committed; this page holds only aggregate geometry.

## Per figure set (medians; sizes in mm on the Origin page, fonts in pt)

"74x60" = graphs whose frame is 74.1 x 59.65 mm (within 1 mm). Scale = how large the graph is shown on the slide
relative to its Origin page.

| Figure set | Origin graphs | with frame | 74x60 | Page | Frame W x H | Frame left / top | Tick labels | Axis titles | Legend | Bold | Major / minor tick | Ticks in | Scale |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 2022 AIS PUF | 173 | 158 | 73 | 108.9 x 83.4 | 74.1 x 59.7 | 18.0 / 9.5 | 12.2 | 13.7 | 11.3 | 49% | 3.8 / 2.0 | 98% | 1.0 |
| 2023 AM Copolyer ReLU | 41 | 36 | 16 | 108.9 x 83.4 | 74.2 x 59.6 | 19.4 / 9.6 | 10.8 | 13.9 | 8.5 | 100% | 3.1 / 1.6 | 97% | 1.0 |
| 2023 MH Copolymer Synapse | 94 | 82 | 53 | 108.9 x 83.4 | 74.1 x 59.7 | 19.4 / 9.7 | 11.4 | 13.7 | 9.1 | 100% | 3.8 / 1.6 | 95% | 1.0 |
| 2025 ACS AMI Polymer CTM | 33 | 19 | 0 | 81.3 x 81.3 | 55.2 x 58.2 | 14.5 / 9.4 | 11.1 | 10.0 | 8.8 | 100% | 3.3 / 1.7 | 100% | 0.6 |
| 2025 ACS Nano BOS Mem | 30 | 26 | 0 | 100.0 x 80.0 | 74.7 x 63.6 | 15.0 / 4.1 | 10.8 | 13.9 | 8.9 | 100% | 3.1 / 1.6 | 85% | 1.0 |
| 2025 AM BN Mem | 123 | 120 | 93 | 108.9 x 83.4 | 73.9 x 59.6 | 21.7 / 5.8 | 14.2 | 14.2 | 9.2 | 10% | 3.3 / 1.6 | 99% | 1.0 |
| 2026 MH 이중보안 | 33 | 29 | 1 | 108.9 x 83.4 | 71.9 x 59.6 | 19.4 / 9.6 | 11.1 | 14.2 | 8.8 | 100% | 3.3 / 1.6 | 100% | 1.0 |
| 2027 Small BNN | 46 | 32 | 5 | 114.5 x 83.4 | 74.4 x 59.6 | 19.4 / 6.6 | 10.8 | 13.9 | 9.6 | 100% | 3.9 / 1.8 | 94% | 0.8 |

## What is common

- **Origin page 108.91 x 83.36 mm, frame 74.1 x 59.65 mm (W:H = 1.24) at 19.4 mm from the left and 9.6 mm from
  the top** in 6 of 8 sets; shown at 100% on the slide. This is the PI's standard Origin graph.
- Tick labels about 11 pt (10.8-11.4) and axis titles about 14 pt (13.7-14.2) in the 2023-2027 sets, Arial Bold.
  Title/label ratio 1.22-1.29, the same as rule R-FONT-03 (1.27). Legend 8.5-9.6 pt (rule: 0.73 x base = 8.0 pt).
- The 2022 AIS PUF and 2025 AM BN Mem sets use 14.2 pt for labels and titles, mostly regular weight.
- Ticks point inward (95-100%). Major ticks 3.1-3.9 pt, minor 1.6-2.0 pt (about half). The rules use 6.5 / 3.5 pt
  at base 15 (4.8 / 2.6 pt at base 11): the PI's Origin ticks are shorter.
- Frame line width cannot be read from most previews (WMF previews draw with 1-pixel cosmetic pens); the EMF sets
  give 0.6-2.1 pt. No change proposed for line widths.

## Other frame families

| Family | Where | Page | Frame | Position (left / top) | Labels |
|---|---|---|---|---|---|
| Narrow, 62 x 60 | 43 graphs (38 in 2022 AIS PUF) | 108.9 x 83.4 | 62.2 x 59.8 | 15.2 / 9.3 | 11.4 / 11.1 |
| Tall, 43 x 75 | 16 graphs (2022 AIS PUF) | 108.9 x 83.4 | 43.4 x 74.9 | 10.9 / 4.1 | 9.7 |
| Square (ACS AMI) | 2025 ACS AMI Polymer CTM | 81.3 x 81.3 | 55.2 x 58.2 | 14.5 / 9.4 | 10-11 |
| 100 x 80 page (ACS Nano) | 2025 ACS Nano BOS Mem | 100.0 x 80.0 | 74.7 x 63.6 | 15.0 / 4.1 | 10.8 / 13.9 |

## Templates made from this (presets, opt-in)

- `Origin PI standard (frame 74 x 60 mm)`: page 108.91 x 83.36, frame 74.11 x 59.65 at 19.39 / 9.60, base 11 pt
  (titles 14 pt by R-FONT-03), ticks in 3.6 / 1.6 pt.
- `Origin PI 14 pt labels (frame 74 x 60 mm)`: same page, frame 73.94 x 59.60 at 22.23 / 5.76, base 14.2 pt.
- `Origin PI square (frame 55 x 58 mm)`: page 81.28 x 81.28, frame 55.22 x 58.19 at 14.51 / 9.38, base 10 pt.
- `Origin PI 100 x 80 page (frame 75 x 64 mm)`: page 100.0 x 80.0, frame 74.66 x 63.60 at 14.99 / 4.10, base 10.8 pt.

Axis title baselines (frame edge to title baseline, medians): 11/14 pt sets x 9.7 mm, y 9.6 mm (y varies 2.9-11.2 mm
with tick label width); 14 pt sets x 13.3, y 13.7; 100 x 80 page x 11.1, y 8.2; square x 8.7 (y not reliable). The
presets carry these as `title_offset_mm`; a y title moves out when long labels such as 10^-12 need the room.

Making the standard template the default for every figure is proposal P-6 (loop/PROPOSALS.md); shorter ticks are P-7.
Both wait for the PI.

## Limits

- Text sizes come from the font height in the preview (Arial em size); superscript exponents (10^-6) are smaller
  texts and are not counted as tick labels.
- Axis title gaps are measured from the text reference point (baseline for Origin's left/baseline alignment).
