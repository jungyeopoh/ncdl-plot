# Extending NCDL Plot

Four kinds of change, from the most common to the rarest. The first three need no change to the program and
live in your folder `~/.ncdlplot` (File > Open my folder), which program updates never touch. Structure and
rules behind them: `docs/ARCHITECTURE.md`.

| you want | do | needs code |
|---|---|---|
| a figure look you reuse (Transfer, Retention ...) | 1. a figure preset | no |
| the program to understand a new CSV/Excel layout | 2. a format file | no |
| to read a file that needs logic (several blocks, odd headers, binary) | 3. an importer | Python |
| a new way of drawing (a plot kind, an effect) | 4. change the graph module | Python, in the program |

## 1. A figure preset

Easiest: open a typical file, set the figure up in the window, then Presets > "Save current as...". The file
lands in `~/.ncdlplot/presets/<name>.json`. To write or edit one by hand:

```json
{
  "schema_version": 1,
  "name": "Transfer - our lab",
  "description": "I_D and |I_G| vs V_G, log axis",
  "x": {"quantity": "voltage", "terminal": "gate"},
  "y": {"quantity": "current", "terminal": ["drain", "gate"]},
  "kind": "line+symbol",
  "palette": "origin",
  "styles": [
    {"when": {"quantity": "current", "terminal": "gate"}, "set": {"line_style": "dash", "marker": "none", "color": "group"}},
    {"when": {"terminal": "drain"}, "set": {"marker": "s"}}
  ],
  "axis": {"y": {"scale": "log", "absolute": true}},
  "size": {"mode": "canvas", "canvas_mm": [111.52, 83.36], "margins_mm": [22.0, 15.41, 14.11, 9.6], "base_pt": 11.0}
}
```

- Columns are chosen by meaning, so the preset works with any file whose importer wrote these words
  (`ncdlplot/formats/vocabulary.py`: quantities such as voltage, current, time, conductance; terminals gate,
  drain, source, body, top, bottom). A terminal is a preference: files without terminal names still work.
- `palette`: auto, origin, gradient, reds, single (+ `single_color`). `series_styles`: one style per curve in
  order. `styles`: rules by meaning, applied last. `when` keys: quantity, terminal, secondary, axis, column
  (regular expression). `set` keys: kind, color ("group" = colour of the first curve of the run), marker,
  marker_fill, marker_size, marker_edge_width, line_style, line_width, fit, fit_text, stat, bins, bar_width.
- `axis`, `frame`, `legend`, `size` take the values of the Figure and Axes panels.
- A preset that cannot be used is listed in orange under the preset list, with the reason.
- Making a preset for someone from their target figure and raw data: follow `docs/PRESET_REQUEST_ko.md`
  (request form in Korean for the requester; the last section is the work order for Claude).

## 2. A format file (new layout, no code)

`~/.ncdlplot/formats/<name>.json` tells the built-in reader which files it is for and what the columns mean.
Example `examples/formats/probe_station.json` (shipped next to NCDLPlot.exe as `examples_formats`):

```json
{
  "schema_version": 1,
  "name": "NCDL probe station CSV",
  "match": {"extension": ".csv", "first_line": "# NCDL probe station", "header_has": ["Vgs[V]", "Ids[A]"]},
  "columns": {
    "Vgs[V]": {"quantity": "voltage", "unit": "V", "symbol": "V_{GS}", "terminal": "gate", "x": true},
    "Ids[A]": {"quantity": "current", "unit": "A", "symbol": "I_{D}", "terminal": "drain", "y": true},
    "Igs[A]": {"quantity": "current", "unit": "A", "symbol": "I_{G}", "terminal": "gate", "y": true, "secondary": true}
  }
}
```

- `match`: every given test must pass: `extension`, `name` (regular expression on the file name),
  `first_line` (starts with), `header_has` (column names present).
- Column keys match the column name exactly, ignoring case, by the name without its unit (`Vg` for `Vg (V)`),
  or `re:<expression>`. Column flags: `x`, `y`, `secondary` (drawn like gate leakage), `group` (one curve per
  value: run, cycle, V_G step), `skip`.
- Columns not listed are recognised automatically.

## 3. An importer (Python)

`~/.ncdlplot/importers/<name>.py`, example `examples/importers/probe_station_csv.py`:

```python
NAME = "My instrument"

def matches(path) -> bool:            # is this file mine?
    ...

def read(path, sheet=None):           # any code; return one of:
    ...                               #  - a pandas DataFrame, optionally with df.attrs["column_meta"] =
                                      #    {"Id (A)": {"quantity": "current", "unit": "A", "symbol": "I_{D}",
                                      #     "terminal": "drain", "secondary": False}}, df.attrs["default_x"] = "Vg (V)",
                                      #    df.attrs["default_y"] = ["Id (A)"]
                                      #  - an ncdlplot.formats.dataset.DataSet
```

- Order: your importers, then your format files, then the built-in Keithley and table readers.
- In the Windows program an importer can use the libraries the program contains (pandas, numpy, openpyxl,
  xlrd, matplotlib, PIL). Importers are code: use only files from people you trust.
- Check it: `python -c "from ncdlplot.io.importers import read_dataset; print(read_dataset('file').validate())"`
  prints `[]` when the result follows format 1.

## 4. A new drawing feature (in the program)

1. Add the setting to `core/spec.py` (a field with a default that keeps old figures unchanged).
2. Draw it in `core/renderer.py`; if presets should set it, add the key to `SERIES_STYLE_KEYS` in
   `core/preset.py` (and document it above).
3. Test it (`tests/`), run `python -m pytest -q`, `python tools/bench.py` (look at the gallery) and, if
   existing figures must not change, `python tools/snapshot.py` against a baseline saved before the change.
4. Default style values (fonts, sizes, tick lengths in `core/theme.py`) change only with the maintainer's
   approval; put before/after figures in `loop/PROPOSALS.md`.
5. If a stored format changes (preset, figure, .ncdl), bump its version and add the conversion
   (`docs/ARCHITECTURE.md` section 5).
