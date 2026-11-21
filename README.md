# NCDL Plot

Origin-style publication XY plots from data files. Same input -> same figure; sizes in mm and pt,
so a figure pasted into PowerPoint at 100% keeps its font sizes.

```
pip install -e .                      # Python 3.11+
ncdlplot quick data.csv               # detect columns, plot, write data.svg/pdf/png + data.json
ncdlplot inspect data.csv             # what each column was detected as
ncdlplot render figure.json           # re-create a figure from its spec
ncdlplot render figure.json --set y.scale=log --set x.range=0,5
```

- Rules: `docs/STYLE_RULES_v0.1.md` (rule IDs are cited in the code).
- Brief: `docs/PROJECT_BRIEF.md`. Improvement loop: `loop/PROTOCOL.md`.
- Tests: `python -m pytest -q`; gallery: `python tools/bench.py` -> `benchmarks/out/gallery.png`.

Disclosure note for papers: figures were plotted with an in-house Python/matplotlib program whose code
was developed with AI assistance; all data and figure designs are the authors' own.
