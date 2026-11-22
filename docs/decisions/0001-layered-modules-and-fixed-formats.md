# 0001 Three modules with fixed formats between them; users edit presets

Date: 2026-11-23. Decided by: PI (Jungyeop Oh) with Claude. Status: accepted, implemented in B-043.

## Context

NCDL Plot will be released as versions (v1, v2, v3 ...) and handed to other people, who adapt it themselves.
Input formats and presets will grow a lot; the graph and output modules change less and are maintained by the
PI from collected requests. Until 2026-11-22 the code had grown feature by feature: the renderer read files,
the automatic column detection used renderer functions, and the gate-leakage look (F-017) had to be written
twice (automatic plot and presets). That makes later updates and debugging expensive.

## Decision

1. Three modules - input (`io`), graph (`core`), output (`export`) - joined only in `pipeline.py`, with the
   import rule in `docs/ARCHITECTURE.md` enforced by `tests/test_layers.py`.
2. Fixed format 1 between input and graph: `formats/dataset.py` (table + meaning of each column in the shared
   vocabulary `formats/vocabulary.py`). Importer code is free (users may write their own in
   `~/.ncdlplot/importers`); only its output is fixed and checked by `DataSet.validate()`.
3. Fixed format 2 between graph and output: the drawn figure with its physical size (`RenderResult`).
4. Presets are the user-facing part: JSON with `schema_version`, columns chosen by meaning (quantity +
   terminal), style rules by meaning; older files are converted, newer ones refused with a message, broken ones
   reported instead of hidden. Users' files live outside the program and survive updates.
5. One definition per rule (e.g. `core/recipe.leakage_look` for the I_G look).
6. Structural changes must not change figures: `tools/snapshot.py` compares 169 figures before/after.

## Consequences

- New instruments: a new importer only; presets keep working if the importer writes the vocabulary words.
- The graph module can be tested without files (a hand-built DataSet is enough, `tests/test_formats.py`).
- User importers in the Windows program can use only the libraries bundled in it (pandas, numpy, openpyxl,
  xlrd ...); importer files are code and should come from people you trust.
- Next steps: B-044 (registries for plot effects and exporters, column-map files for simple CSVs without
  code), B-045 (hand-over documents, distributable CLAUDE.md, reference figures per preset).
