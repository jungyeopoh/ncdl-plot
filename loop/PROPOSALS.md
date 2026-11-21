# Proposals waiting for PI approval

Defaults the rules file does not fix, chosen by Claude. Kept until the PI decides.

| # | Proposal | Current behaviour | Why |
|---|---|---|---|
| P-1 | Default size: frame 70 x 56 mm, base 10 pt | used when a file is plotted without a template | rules fix only the 1.25:1 ratio; R7a used 105.6 x 87.2 mm at 15 pt |
| P-2 | Auto log y: current >= 4 decades, resistance >= 2 decades | transfer/memristor -> log, R7a I-V (3.8 dec) stays linear | matches R7a and typical transfer plots |
| P-3 | (decided by PI 2026-11-22: sweeps line + symbols) Auto symbols: <= 40 points per series, or pulse/cycle X up to 400 points; else lines | dense sweeps as lines | R-DATA-01 measured = symbols, but 200+ point sweeps read better as lines |
| P-4 | Parameter sweeps (>= 3 ordered values) use the lab gradient (R-COLOR-01) sampled evenly | output curves V_G 0..4 V green -> red | R-COLOR-01 |
| P-5 | Scope changes in plan section 4 (dual y, bars, fits earlier) | not applied beyond backlog order | plan doc |
