# Proposals waiting for PI approval

Defaults the rules file does not fix, chosen by Claude. Kept until the PI decides.

| # | Proposal | Current behaviour | Why |
|---|---|---|---|
| P-1 | Default size: frame 70 x 56 mm, base 10 pt | used when a file is plotted without a template | rules fix only the 1.25:1 ratio; R7a used 105.6 x 87.2 mm at 15 pt |
| P-2 | Auto log y: current >= 4 decades, resistance >= 2 decades | transfer/memristor -> log, R7a I-V (3.8 dec) stays linear | matches R7a and typical transfer plots |
| P-3 | (decided by PI 2026-11-22: sweeps line + symbols) Auto symbols: <= 40 points per series, or pulse/cycle X up to 400 points; else lines | dense sweeps as lines | R-DATA-01 measured = symbols, but 200+ point sweeps read better as lines |
| P-4 | Parameter sweeps (>= 3 ordered values) use the lab gradient (R-COLOR-01) sampled evenly | output curves V_G 0..4 V green -> red | R-COLOR-01 |
| P-5 | Scope changes in plan section 4 (dual y, bars, fits earlier) | not applied beyond backlog order | plan doc |
| P-6 | Default size = the PI's Origin standard: page 108.91 x 83.36 mm, frame 74.11 x 59.65 mm at 19.39 / 9.60 mm, base 11 pt (titles 14 pt) - replaces P-1. Before/after: docs/proposals/P-6_origin_pi_size.png | default frame 70 x 56 mm, base 10 pt; the standard is available as preset "Origin PI standard" | F-008 survey (docs/F008_origin_survey.md): 6 of 8 figure sets use this page and frame |
| P-7 | Tick lengths from the PI's Origin graphs: major 3.6 pt, minor 1.6 pt at base 11 (rule R-AXIS-03: 6.5 / 3.5 pt at base 15 = 4.8 / 2.6 pt at base 11) | rule values; the Origin presets already use 3.6 / 1.6 | PI's Origin ticks 3.1-3.9 / 1.6-2.0 pt in all 8 sets |

