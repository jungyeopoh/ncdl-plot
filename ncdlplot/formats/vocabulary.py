"""Shared vocabulary: what a column is. Importers write these words; presets and the automatic recipe read them.

Rules (they keep presets and importers from different people compatible):
- add new quantities or terminals at the end; never rename or remove one (old presets name them);
- a quantity says WHAT is measured (voltage, current, time ...); the terminal says WHERE (gate, drain ...);
- symbols use the text notation of core/markup.py (V_{G}, cm^{-1}).
"""
from __future__ import annotations

# quantity -> (axis symbol, SI base unit)
QUANTITIES = {
    "voltage": ("V", "V"), "current": ("I", "A"), "time": ("t", "s"), "frequency": ("f", "Hz"),
    "capacitance": ("C", "F"), "conductance": ("G", "S"), "resistance": ("R", "Ω"),
    "count": ("N", ""), "temperature": ("T", "K"), "wavenumber": ("Raman Shift", "cm^{-1}"),
    "energy": ("Binding Energy", "eV"), "wavelength": ("Wavelength", "nm"), "intensity": ("Intensity", "a.u."),
    "percent": ("Accuracy", "%"), "power": ("P", "W"), "charge": ("Q", "C"), "unknown": ("", ""),
}

# FET / memristor terminals a voltage or current column can belong to (format 1, ColumnInfo.terminal)
TERMINALS = ("gate", "drain", "source", "body", "top", "bottom")

# typical axis choice per quantity: the automatic recipe and the column guesser break ties with these
X_PREFERENCE = ["time", "frequency", "count", "wavenumber", "energy", "wavelength", "temperature", "voltage"]
Y_PREFERENCE = ["current", "conductance", "resistance", "intensity", "capacitance", "frequency", "percent",
                "voltage", "charge", "power", "time", "unknown"]
