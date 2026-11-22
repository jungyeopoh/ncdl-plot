"""The fixed formats between the modules (see docs/ARCHITECTURE.md).

- vocabulary.py : the shared words for what a column is (quantity names, terminals). Importers write them,
                  presets and the automatic recipe read them. Add words here, never rename them.
- dataset.py    : format 1, what every importer hands to the graph module (DataSet).
Nothing here imports another part of ncdlplot.
"""
