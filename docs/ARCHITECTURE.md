# NCDL Plot architecture

Read this before changing code. It says where things live, what may depend on what, and where each kind of
change goes. Decisions and their reasons: `docs/decisions/`. The rule in section 2 is checked by
`tests/test_layers.py`; if that test fails, the change broke the structure.

## 1. Three modules, two fixed formats

```
 file (CSV, Excel, Keithley, your format)
        |
  INPUT module  ncdlplot/io          importers: any code that turns a file into format 1
        |
  [format 1]    ncdlplot/formats/dataset.py   DataSet = table + what each column means
        |
  GRAPH module  ncdlplot/core        recipe (preset or automatic) -> FigureSpec -> drawn figure
        |
  [format 2]    core/renderer.py RenderResult  drawn figure + physical size (mm) + warnings
        |
  OUTPUT module ncdlplot/export      PNG / SVG / PDF files, .ncdl figure files (gui/clipboard_win.py: copy)
```

`ncdlplot/pipeline.py` joins the modules (`render`, `auto_spec`, `load_tables`, `describe`). The window
(`gui/`), batch export (`batch.py`) and the command line (`cli/`) call the pipeline and the modules.

Who changes what (PI's long-term model, 2026-11-23):

| who | changes | form | survives a program update |
|---|---|---|---|
| users | figure presets, their own importers | JSON in `~/.ncdlplot/presets`; `.py` in `~/.ncdlplot/importers` or no-code `.json` in `~/.ncdlplot/formats` | yes (user folder) |
| deeper users | small graph-module changes | code | via the PI's next version |
| maintainer (PI) | graph and output modules, the formats | code | - |

## 2. Dependency rule

| part | may import |
|---|---|
| `formats/` (vocabulary, dataset) | nothing else in ncdlplot |
| `common/` (units, tables, labels) | formats |
| `io/` input | formats, common |
| `core/` graph | formats, common |
| `export/` output | formats, common, core.spec, core.theme |
| `pipeline.py`, `gui/`, `cli/`, `batch.py` | anything |

A piece needed on both sides goes to `common/` (pure helpers) or `formats/` (shared words and shapes).

## 3. Format 1: the data set (the contract between importers and everything else)

`formats/dataset.py`:

- `table`: pandas DataFrame, one column per quantity (text columns for names/categories).
- `columns`: one `ColumnInfo` per table column, same order: `quantity` (word from `formats/vocabulary.py`),
  `unit`, `symbol` (axis notation such as `V_{G}`), `terminal` (gate / drain / source / body / top / bottom),
  `features` (hints: `x_hint`, `y_hint`, `group_hint`, `secondary` (e.g. gate leakage), `skip`, `error`, and
  the measured shape: `sweep`, `monotonic`, `blocks`, `decades` ...).
- `source`, `sheet`, `sha256`, `kind` (`columns` or `matrix`), `info` (free facts for the File info tab).
- `validate()` returns the problems in plain words. Every importer's output must validate.
- `ColumnInfo.role` is decided by the graph side; importers leave it.

The vocabulary is the glue: a preset that says "current at the gate" works with every importer that writes
those words. Add words at the end of `formats/vocabulary.py`; never rename or remove one.

## 4. Where each kind of change goes

| change | place | check |
|---|---|---|
| a new file type / instrument | a format file (`examples/formats/probe_station.json`, no code) or a user importer (`examples/importers/probe_station_csv.py`), or a built-in in `io/` registered in `io/importers.py` | `tests/test_formats.py`: output validates |
| better column recognition | `io/columns.py` (words, units, terminals) | `tests/test_detect.py` |
| a new figure recipe | a preset JSON (schema v1, `core/preset.py` docstring) | load it in the window; `presets.problems()` empty |
| automatic plotting choices | `core/auto.py` (format 1 -> FigureSpec) | `tests/test_detect.py`, gallery |
| preset behaviour (column choice, styles, rules) | `core/recipe.py` | `tests/test_presets_v1.py` |
| a new drawing feature (plot kind, effect) | `core/spec.py` (the field) + `core/renderer.py` (drawing) | tests + gallery |
| layout, ticks, fonts | `core/layout.py`, `core/ticks.py`, `core/theme.py` (default values need PI approval) | `tests/test_gates.py` |
| file output | `export/save.py`, `export/bundle.py` | `tests/test_bundle.py`, exe self-test |
| window | `gui/main_window.py`, state in `gui/session.py` | `tests/test_gui.py` |

## 5. Versions of the stored formats

| stored thing | version field | reader |
|---|---|---|
| preset JSON | `schema_version` (1) | `core/preset.py migrate()` converts older, refuses newer |
| format file JSON | `schema_version` (1) | `io/importers.py _load_format_file()` refuses newer |
| figure spec JSON | `schema_version` ("0.1") | `core/spec.py migrate_spec()` |
| .ncdl figure file | manifest `format` ("ncdl-figure/1") | `export/bundle.py open_bundle()` refuses newer |
| data set | `DataSet.format_version` ("1") | in memory only |

When a stored format changes: bump its version, add the conversion step to its reader, add a test with an old
file. Within program version 1.x, presets written by 1.0 must keep working.

## 6. Checks before every commit

- `python -m pytest -q` (includes the layer rule and the format checks)
- `python tools/bench.py`, then look at `benchmarks/out/gallery.png`
- presets: `python tools/preset_gallery.py` -> `benchmarks/out/presets.png` (every built-in preset on its sample)
- refactors that must not change figures: `python tools/snapshot.py --save` before, `python tools/snapshot.py`
  after (169 figures compared by spec and pixels)
