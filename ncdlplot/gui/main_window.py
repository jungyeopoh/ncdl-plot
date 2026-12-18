"""NCDL Plot main window (PySide6), laid out after the PI's sketch (docs/pi_ui_sketch_2026-11-22.png).

  menu bar (window options)
  left top     : Figure panel  - canvas size, frame size and position, base font, frame line, ticks
  left bottom  : Graph panel   - data columns (quantity, role), axes grid (X | Y | Y right),
                                 plots table (one row per plotted column: show, type, colour, symbol, ...), legend
  right top    : preview drawn by the same renderer as the exported files; Copy / Save / Export / Zoom
  right bottom : tabs - checks (overlaps, warnings), data preview, templates

Every control edits the Session; a short timer re-renders, so changes show at once.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import shiboken6
from PySide6.QtCore import QByteArray, QEvent, QMimeData, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QImage, QKeySequence, QPixmap, QTextDocument
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog,
                               QMenu, QStyle, QStyledItemDelegate, QStyleOptionViewItem, QToolButton,
                               QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QSplitter,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget,
                               QDialog, QDialogButtonBox, QFormLayout)

from .. import __version__
from ..core import preset as presets
from ..core.markup import plain, to_html
from .session import QUANTITY_LABELS, ROLE_LABELS, ROLES, Session, series_key

DATA_FILTER = "Data (*.csv *.txt *.tsv *.dat *.xlsx *.xls);;All files (*)"
KINDS = [("Line", "line"), ("Scatter", "scatter"), ("Line+Sym", "line+symbol"), ("Bar", "bar"),
         ("CDF", "cdf"), ("Histogram", "hist"), ("Histogram %", "hist%"), ("Box", "box"),
         ("Box + points", "box+pts"), ("Box per column", "box-col")]
BOX_KINDS = {"box": ("x", False), "box+pts": ("x", True), "box-col": ("series", True)}   # O-002
# B-015: type = kind + statistic (+ histogram bar height, O-001)
STAT_KINDS = {"cdf": ("line+symbol", "cdf", None), "hist": ("bar", "hist", "count"),
              "hist%": ("bar", "hist", "percent")}
MARKERS = [("○", "o"), ("□", "s"), ("△", "^"), ("▽", "v"),
           ("◇", "D"), ("+", "+"), ("×", "x"), ("none", "none")]
FILLS = [("Hollow", "white"), ("Filled", "filled")]
FITS = [("—", ""), ("Linear", "linear"), ("Exp", "exp"), ("2-Exp", "double_exp"),
        ("Satur.", "saturation"), ("Power", "power"), ("Gauss", "gauss")]
LINES = [("Solid", "solid"), ("Dash", "dash"), ("Dot", "dot"), ("Dash-dot", "dashdot"), ("None", "none")]
LEGEND_LOCS = ["auto", "upper left", "upper center", "upper right", "center left", "center", "center right",
               "lower left", "lower center", "lower right", "curves", "custom (mm)"]
PALETTES = [("colours: auto", "auto"), ("colours: Origin", "origin"), ("colours: rainbow", "rainbow"),
            ("colours: grey + last red", "grey_highlight"), ("colours: green-to-red", "gradient"),
            ("colours: reds", "reds")]
CMAPS = [("map: blues", "Blues"), ("map: black / white", "Greys"), ("map: blue-white-red", "bwr"),
         ("map: reds", "Reds"), ("map: viridis", "viridis"), ("map: rainbow", "jet")]
LEGEND_FILLS = [("fill: auto", None), ("fill: white", "#ffffff"), ("fill: none", "none"),
                ("fill: light grey", "#f0f0f0"), ("fill: colour...", "pick")]


def _num(text: str):
    text = text.strip().replace("−", "-")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _combo(items, current=None) -> QComboBox:
    c = QComboBox()
    for label, data in items:
        c.addItem(label, data)
    if current is not None:
        i = c.findData(current)
        c.setCurrentIndex(max(i, 0))
    return c


def _auto_spin(lo, hi, step=0.1, decimals=1, suffix="") -> QDoubleSpinBox:
    """Spin box whose lowest value reads 'auto' (= rule value)."""
    s = QDoubleSpinBox()
    s.setRange(lo - step, hi)
    s.setSingleStep(step)
    s.setDecimals(decimals)
    s.setSuffix(suffix)
    s.setSpecialValueText("auto")
    s.setValue(lo - step)
    return s


def _auto_value(spin: QDoubleSpinBox):
    return None if spin.value() <= spin.minimum() + 1e-9 else spin.value()


class ColorButton(QPushButton):
    """Shows a colour; click to pick, right-click to go back to automatic."""
    changed = Signal(object)

    def __init__(self, color: str | None = None, allow_auto=True):
        super().__init__()
        self.allow_auto = allow_auto
        self.setFixedWidth(46)
        self.set_color(color)
        self.clicked.connect(self._pick)

    def set_color(self, color):
        self.color = color
        if color:
            self.setStyleSheet(f"background:{color}; border:1px solid #555;")
            self.setText("")
        else:
            self.setStyleSheet("")
            self.setText("auto")

    def _pick(self):
        c = QColorDialog.getColor(QColor(self.color or "#000000"), self, "Colour")
        if c.isValid():
            self.set_color(c.name().upper())
            self.changed.emit(self.color)

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton and self.allow_auto:
            self.set_color(None)
            self.changed.emit(None)
            return
        super().mousePressEvent(e)


class RichTextDelegate(QStyledItemDelegate):
    """Shows notation rendered (V_{G} -> V with subscript G); editing still uses the plain notation."""

    @staticmethod
    def html(index) -> str:
        return to_html(index.data(Qt.DisplayRole))

    def paint(self, painter, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.text = ""
        style = opt.widget.style()
        style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)
        rect = style.subElementRect(QStyle.SE_ItemViewItemText, opt, opt.widget)   # right of a checkbox (UI-06)
        doc = QTextDocument()
        doc.setDefaultFont(opt.font)
        doc.setHtml(self.html(index))
        painter.save()
        painter.translate(rect.left() + 3, opt.rect.top() + (opt.rect.height() - doc.size().height()) / 2)
        doc.drawContents(painter)
        painter.restore()


GREEK_KEYS = ["\u03b1", "\u03b2", "\u03b3", "\u03b4", "\u03b5", "\u03b8", "\u03bb", "\u00b5", "\u03c0",
              "\u03c1", "\u03c3", "\u03c4", "\u03c6", "\u03c9", "\u0394", "\u03a9"]
# UI-04: Origin text-toolbar symbols (all in the theme font: Arial / Liberation Sans, plain text and mathtext)
SYMBOL_KEYS = [("\u00b0", "degree"), ("\u00b1", "plus-minus"), ("\u00d7", "times"), ("\u03a9", "ohm"),
               ("\u2248", "approx."), ("\u00b7", "dot")]


class NotationBar(QWidget):
    """x_ / x^ / Greek + symbols buttons that type into the last text field you used in the same window
    (axis titles, legend title, Plots label cells; a dialog gets its own bar, UI-04)."""

    def __init__(self, default: QLineEdit | None = None):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(3)
        self.target: QLineEdit | None = default
        QApplication.instance().focusChanged.connect(self._focus)
        for text, tip, ins, back in (("x\u2082", "subscript: _{ }", "_{}", 1), ("x\u00b2", "superscript: ^{ }", "^{}", 1)):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, s=ins, k=back: self.insert(s, k))
            h.addWidget(b)
        g = QToolButton()
        g.setText("\u03b1\u03b2 \u25be")
        g.setToolTip("Greek letters and symbols (\u00b0 \u00b1 \u00d7 \u03a9 \u2248)")
        g.setFocusPolicy(Qt.NoFocus)
        g.setPopupMode(QToolButton.InstantPopup)
        self.menu = menu = QMenu(g)
        menu.addSection("Greek")
        for ch in GREEK_KEYS:
            menu.addAction(ch, lambda c=ch: self.insert(c, 0))
        menu.addSection("Symbols")
        for ch, name in SYMBOL_KEYS:
            menu.addAction(f"{ch}   {name}", lambda c=ch: self.insert(c, 0))
        g.setMenu(menu)
        self.menu_button = g
        h.addWidget(g)

    def _focus(self, old, new):
        # only fields of this bar's own window: a closed dialog's field must not stay the target
        if isinstance(new, QLineEdit) and new.window() is self.window():
            self.target = new

    def insert(self, text, back):
        t = self.target
        if t is None or not shiboken6.isValid(t) or not t.isVisible():
            return                                   # e.g. the Plots cell editor closed meanwhile
        t.insert(text)
        t.setCursorPosition(t.cursorPosition() - back)
        t.setFocus()
        self._apply(t)

    @staticmethod
    def _apply(t: QLineEdit):
        """UI-07: an insert applies at once, as Enter would (the field keeps the focus and stays open)."""
        view = t.parent().parent() if t.parent() is not None else None
        if isinstance(view, QAbstractItemView) and t.parent() is view.viewport():
            view.itemDelegateForIndex(view.currentIndex()).commitData.emit(t)   # cell editor -> model
        elif not isinstance(t.parent(), QComboBox):    # e.g. legend title; a combo's text is not figure text
            t.editingFinished.emit()


# ====================================================================== figure panel
# ---------------------------------------------------------------- column meanings (F-031)
TERMINAL_WORDS = {"gate": "gate", "drain": "drain", "source": "source", "body": "body", "top": "top electrode",
                  "bottom": "bottom electrode"}


def column_meaning(c, df, is_formula: bool) -> tuple[str, str]:
    """Plain words for the 'What it is' column and its tooltip (F-031: the PI asked what 'Run' is)."""
    conf = f"recognised with {c.confidence * 100:.0f}% confidence from the name, unit and values"
    if is_formula:
        return "ƒ formula column", "computed from other columns (Formula columns...)"
    if c.name in ("Run", "Cycle") and c.name in df.columns and df.attrs.get("runs"):
        n = df[c.name].nunique()
        word = "measurement repeat" if c.name == "Run" else "cycle of the measurement"
        return (f"{word} no. (1-{n})",
                f"The Keithley file holds {n} repeats of this test (sheets Data, Append1, Append2 ...); this column "
                f"numbers them. Role 'Series by' draws one curve per {c.name.lower()}; the sheet list above the "
                "table picks one repeat or all.")
    if c.role == "constant":
        v = df[c.name].dropna()
        val = f" {v.iloc[0]:g} {c.unit}".rstrip() if len(v) and pd.api.types.is_numeric_dtype(v) else ""
        return f"constant{val}", "the same value in every row (e.g. the fixed drain voltage); not plotted by itself"
    if c.role == "flag":
        return "0/1 flag", "only 0 and 1 (e.g. compliance hit); not plotted by itself"
    if c.quantity == "category":
        return "names (categories)", "text values: used as names on the X axis or as series"
    q = c.quantity if c.quantity != "unknown" else "unknown quantity"
    t = TERMINAL_WORDS.get(getattr(c, "terminal", None) or "")
    unit = f" ({c.unit})" if c.unit else ""
    return f"{t + ' ' if t else ''}{q}{unit}", conf


# ---------------------------------------------------------------- annotations (O-003)
ANN_KINDS = {"texts": "Text", "ref_lines": "Line", "shades": "Shade", "arrows": "Arrow"}
TEXT_SIZES = [("label size", "label"), ("small", "small"), ("legend size", "legend"), ("title size", "title")]
REF_STYLES = [("dotted", [1.0, 2.0]), ("dashed", "dash"), ("solid", "solid")]


def ann_summary(kind: str, d: dict) -> str:
    """One line per annotation in the list."""
    if kind == "texts":
        where = f"{d['pos'][0]:g}, {d['pos'][1]:g} {'mm' if d.get('coords') == 'mm' else ('data' if d.get('coords') == 'data' else 'frame')}"
        return f"Text  '{d['text']}'  at {where}"
    if kind == "ref_lines":
        lab = f"  '{d['label']}'" if d.get("label") else ""
        return f"Line  {d.get('axis', 'y')} = {d['value']:g}{lab}"
    if kind == "shades":
        lab = f"  '{d['label']}'" if d.get("label") else ""
        return f"Shade  {d.get('axis', 'x')} {d['range'][0]:g} .. {d['range'][1]:g}{lab}"
    t = f"  '{d['text']}'" if d.get("text") else ""
    return (f"Arrow  ({d['start'][0]:g}, {d['start'][1]:g}) -> ({d['end'][0]:g}, {d['end'][1]:g})"
            f" {d.get('coords', 'data')}{t}")


class NumberEdit(QLineEdit):
    """A number box that accepts 1e-9 style values (log axes) and shows its problem in red."""
    def __init__(self, value=None):
        super().__init__("" if value is None else f"{value:g}")
        self.setMinimumWidth(90)

    def value(self) -> float:
        try:
            v = float(self.text().replace(",", "."))
        except ValueError:
            self.setStyleSheet("border: 1px solid #c00;")
            raise ValueError(f"'{self.text()}' is not a number") from None
        self.setStyleSheet("")
        return v


class AnnotationDialog(QDialog):
    """Add or edit one annotation: text, reference line, shaded range or arrow."""
    def __init__(self, kind: str, d: dict | None = None, parent=None):
        super().__init__(parent)
        self.kind, d = kind, dict(d or {})
        self.setWindowTitle(f"{ANN_KINDS[kind]} on the figure")
        f = QFormLayout(self)
        self.w = {}
        if kind == "texts":
            self.w["text"] = QLineEdit(d.get("text", ""))
            self.w["text"].setPlaceholderText("e.g. Read @ 0.2 V, V_{G} = 1 V")
            self.w["coords"] = _combo([("mm from the frame's top-left", "mm"), ("data values", "data"),
                                       ("frame fraction (0-1)", "axes")], d.get("coords", "mm"))
            pos = d.get("pos", (5.0, 4.0))
            self.w["x"], self.w["y"] = NumberEdit(pos[0]), NumberEdit(pos[1])
            self.w["size"] = _combo(TEXT_SIZES, d.get("size", "label"))
            self.w["color"] = ColorButton(d.get("color", "#000000"), allow_auto=False)
            for lab, key in (("Text", "text"), ("Place by", "coords"), ("X", "x"), ("Y", "y"), ("Size", "size"),
                             ("Colour", "color")):
                f.addRow(lab, self.w[key])
        elif kind == "ref_lines":
            self.w["axis"] = _combo([("vertical (x = value)", "x"), ("horizontal (y = value)", "y")], d.get("axis", "x"))
            self.w["value"] = NumberEdit(d.get("value", 0.0))
            self.w["label"] = QLineEdit(d.get("label") or "")
            self.w["label"].setPlaceholderText("optional, e.g. O1s")
            st = d.get("style", [1.0, 2.0])
            self.w["style"] = _combo(REF_STYLES)
            self.w["style"].setCurrentIndex(next((i for i, (_, v) in enumerate(REF_STYLES) if v == st), 0))
            self.w["color"] = ColorButton(d.get("color", "#808080"), allow_auto=False)
            for lab, key in (("Direction", "axis"), ("Value", "value"), ("Label", "label"), ("Line", "style"),
                             ("Colour", "color")):
                f.addRow(lab, self.w[key])
        elif kind == "shades":
            self.w["axis"] = _combo([("x range (vertical band)", "x"), ("y range (horizontal band)", "y")],
                                    d.get("axis", "x"))
            r = d.get("range", (0.0, 1.0))
            self.w["lo"], self.w["hi"] = NumberEdit(r[0]), NumberEdit(r[1])
            self.w["label"] = QLineEdit(d.get("label") or "")
            self.w["color"] = ColorButton(d.get("color", "#DAE3F3"), allow_auto=False)
            for lab, key in (("Range of", "axis"), ("From", "lo"), ("To", "hi"), ("Label", "label"), ("Colour", "color")):
                f.addRow(lab, self.w[key])
        else:
            self.w["coords"] = _combo([("data values", "data"), ("mm from the frame's top-left", "mm")],
                                      d.get("coords", "data"))
            a, b = d.get("start", (0.0, 0.0)), d.get("end", (1.0, 1.0))
            self.w["x1"], self.w["y1"] = NumberEdit(a[0]), NumberEdit(a[1])
            self.w["x2"], self.w["y2"] = NumberEdit(b[0]), NumberEdit(b[1])
            self.w["text"] = QLineEdit(d.get("text") or "")
            self.w["text"].setPlaceholderText("optional, written at the start, e.g. SET")
            self.w["color"] = ColorButton(d.get("color", "#000000"), allow_auto=False)
            for lab, key in (("Place by", "coords"), ("From X", "x1"), ("From Y", "y1"), ("Head X", "x2"),
                             ("Head Y", "y2"), ("Text", "text"), ("Colour", "color")):
                f.addRow(lab, self.w[key])
        field = self.w.get("text") or self.w.get("label")
        self.notation = NotationBar(default=field)   # UI-04: the main window's bar is blocked by this dialog
        f.insertRow(0, "", self.notation)
        self.error = QLabel()
        self.error.setStyleSheet("color: #c00;")
        f.addRow(self.error)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self._ok)
        bb.rejected.connect(self.reject)
        f.addRow(bb)
        self.result_dict = None

    def _ok(self):
        try:
            self.result_dict = self.values()
        except ValueError as e:
            self.error.setText(str(e))
            return
        self.accept()

    def values(self) -> dict:
        w, k = self.w, self.kind
        if k == "texts":
            if not w["text"].text().strip():
                raise ValueError("Write a text")
            return {"text": w["text"].text(), "pos": (w["x"].value(), w["y"].value()), "coords": w["coords"].currentData(),
                    "size": w["size"].currentData(), "color": w["color"].color}
        if k == "ref_lines":
            d = {"axis": w["axis"].currentData(), "value": w["value"].value(), "style": w["style"].currentData(),
                 "color": w["color"].color}
            if w["label"].text().strip():
                d["label"] = w["label"].text().strip()
            return d
        if k == "shades":
            d = {"axis": w["axis"].currentData(), "range": (w["lo"].value(), w["hi"].value()), "color": w["color"].color}
            if w["label"].text().strip():
                d["label"] = w["label"].text().strip()
            return d
        d = {"coords": w["coords"].currentData(), "start": (w["x1"].value(), w["y1"].value()),
             "end": (w["x2"].value(), w["y2"].value()), "color": w["color"].color}
        if w["text"].text().strip():
            d["text"] = w["text"].text().strip()
        return d



TICK_KEYS = ("tick_dir", "opposite", "label_rotation", "label_size", "grid", "first_major", "ticks", "tick_texts",
             "label_bold")
BOLD_CHOICES = [("auto", None), ("bold", True), ("regular", False)]   # UI-05: auto = the theme (bold)


def _num_list(text: str):
    vals = [_num(t) for t in text.replace(";", ",").split(",") if t.strip()]
    return None if not vals or any(v is None for v in vals) else vals


def tick_summary(o: dict) -> str:
    """Button text: what is set in the Ticks dialog."""
    bits = []
    if o.get("tick_dir"):
        bits.append(o["tick_dir"])
    if o.get("opposite", "none") != "none":
        bits.append("4 sides")
    if o.get("grid", "none") != "none":
        bits.append("grid")
    if o.get("ticks") or o.get("tick_texts"):
        bits.append("custom")
    if o.get("label_bold") is not None:
        bits.append("bold numbers" if o["label_bold"] else "regular numbers")
    elif o.get("label_rotation") or o.get("label_size"):
        bits.append("numbers")
    return "Ticks: " + ", ".join(bits) if bits else "Ticks…"


class TicksDialog(QDialog):
    """UI-01: Origin's axis dialog (Ticks / Tick Labels / Grids) for one axis."""

    def __init__(self, parent, name: str, o: dict):
        super().__init__(parent)
        self.setWindowTitle(f"Ticks - {name}")
        f = QFormLayout(self)
        self.dir = _combo([("as the figure (Figure panel)", None), ("in", "in"), ("out", "out"), ("both", "both")])
        self.opp = _combo([("bottom/left only", "none"), ("ticks on the other side too", "ticks"),
                           ("ticks and numbers on the other side", "ticks+numbers")])
        self.size = _auto_spin(4, 30, 0.5, 1, " pt")
        self.bold = _combo(BOLD_CHOICES, o.get("label_bold"))
        self.bold.setToolTip("tick numbers bold or regular (auto = the style: bold)")
        self.rot = QSpinBox()
        self.rot.setRange(-90, 90)
        self.rot.setSuffix(" °")
        self.grid = _combo([("no grid", "none"), ("at major ticks", "major"), ("major + minor", "both")])
        self.first = NumberEdit()
        self.first.setPlaceholderText("auto")
        self.first.setToolTip("value of the first major tick; the step continues from it")
        self.pos = QLineEdit()
        self.pos.setPlaceholderText("e.g. 0, 0.5, 1  (empty = automatic)")
        self.txt = QLineEdit()
        self.txt.setPlaceholderText("e.g. off, half, on  (empty = the numbers)")
        self.txt.setToolTip("texts for the ticks, in order; V_{G}, \\mu and other title codes work")
        for w_, k in ((self.dir, "tick_dir"), (self.opp, "opposite"), (self.grid, "grid")):
            w_.setCurrentIndex(max(w_.findData(o.get(k) if o.get(k) is not None else w_.itemData(0)), 0))
        if o.get("label_size"):
            self.size.setValue(o["label_size"])
        self.rot.setValue(int(o.get("label_rotation") or 0))
        if o.get("first_major") is not None:
            self.first.setText(f"{o['first_major']:g}")
        self.pos.setText(", ".join(f"{v:g}" for v in o.get("ticks") or []))
        self.txt.setText(", ".join(o.get("tick_texts") or []))
        f.addRow("Direction", self.dir)
        f.addRow("Top / right side", self.opp)
        size_row = QWidget()
        h = QHBoxLayout(size_row)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(self.size)
        h.addWidget(self.bold)
        f.addRow("Number size / weight", size_row)
        f.addRow("Number rotation", self.rot)
        f.addRow("Grid lines", self.grid)
        f.addRow("First tick at", self.first)
        f.addRow("Tick positions", self.pos)
        f.addRow("Tick texts", self.txt)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def values(self) -> dict:
        texts = [t.strip() for t in self.txt.text().split(",")] if self.txt.text().strip() else None
        return {"tick_dir": self.dir.currentData(), "opposite": self.opp.currentData(),
                "label_size": _auto_value(self.size), "label_rotation": self.rot.value() or None,
                "grid": self.grid.currentData(), "first_major": _num(self.first.text()),
                "ticks": _num_list(self.pos.text()), "tick_texts": texts, "label_bold": self.bold.currentData()}


class SeriesMoreDialog(QDialog):
    """Line joining, symbol outline colour and error bars of one curve (Origin Plot Details, less used tabs)."""
    def __init__(self, s, columns: list[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"More for {s.label or s.y}")
        f = QFormLayout(self)
        self.connect_box = _combo([("straight", "straight"), ("spline (smooth)", "spline"), ("step", "step")],
                                  s.connect)
        self.edge = ColorButton(s.marker_edge_color, allow_auto=True)
        errs = [("—", None)] + [(c, c) for c in columns if c not in (s.x, s.y)]
        self.yerr = _combo(errs, s.yerr)
        self.yerr_minus = _combo([("same as +", None)] + errs[1:], s.yerr_minus)   # O-029
        self.xerr = _combo(errs, s.xerr)
        self.style = _combo([("bars", "bars"), ("shaded band (y ± error)", "band")], s.error_style)
        self.cap = _auto_spin(0, 20, 0.5, 1)
        if s.error_cap is not None:
            self.cap.setValue(s.error_cap)
        for lab, w in (("Line joins points by", self.connect_box), ("Symbol outline colour", self.edge),
                       ("Y error (±, or +) column", self.yerr), ("Y error (−) column", self.yerr_minus),
                       ("X error (±) column", self.xerr),
                       ("Errors drawn as", self.style), ("Cap length (pt)", self.cap)):
            f.addRow(lab, w)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)

    def values(self) -> dict:
        return {"connect": self.connect_box.currentData(), "marker_edge_color": self.edge.color,
                "yerr": self.yerr.currentData(), "yerr_minus": self.yerr_minus.currentData(),
                "xerr": self.xerr.currentData(),
                "error_style": self.style.currentData(), "error_cap": _auto_value(self.cap)}


class LegendEntriesDialog(QDialog):
    """O-026: show / hide and reorder legend entries (Origin legend 'Properties')."""
    def __init__(self, states: list[tuple[str, bool]], parent=None):
        super().__init__(parent)
        self.setWindowTitle("Legend entries")
        v = QVBoxLayout(self)
        v.addWidget(QLabel("Ticked = shown. Drag or use Up / Down to change the order."))
        self.list = QListWidget()
        self.list.setDragDropMode(QListWidget.InternalMove)
        self.list.setItemDelegate(RichTextDelegate(self.list))     # UI-06: I_{G} shows as I with subscript G
        for lab, on in states:
            it = QListWidgetItem(lab)
            it.setData(Qt.UserRole, lab)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if on else Qt.Unchecked)
            self.list.addItem(it)
        v.addWidget(self.list)
        row = QHBoxLayout()
        for text, step in (("Up", -1), ("Down", 1)):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, d=step: self.move(d))
            row.addWidget(b)
        row.addStretch()
        v.addLayout(row)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        v.addWidget(bb)

    def move(self, step):
        i = self.list.currentRow()
        j = i + step
        if i < 0 or not 0 <= j < self.list.count():
            return
        it = self.list.takeItem(i)
        self.list.insertItem(j, it)
        self.list.setCurrentRow(j)

    def states(self) -> list[tuple[str, bool]]:
        return [(self.list.item(i).data(Qt.UserRole), self.list.item(i).checkState() == Qt.Checked)
                for i in range(self.list.count())]



class FigurePanel(QGroupBox):
    """Canvas, frame size/position (Origin page/layer), base font, frame line and ticks."""
    changed = Signal()

    def __init__(self):
        super().__init__("Figure")
        g = QGridLayout(self)
        g.setHorizontalSpacing(6)
        self.mode = _combo([("Frame fixed, canvas auto", "frame"), ("Page fixed, frame position set", "page")])
        self.base = QDoubleSpinBox()
        self.base.setRange(5, 30)
        self.base.setSuffix(" pt")
        self.base.setValue(10)

        def mm(v, lo=1, hi=400):
            s = QDoubleSpinBox()
            s.setRange(lo, hi)
            s.setDecimals(1)
            s.setSuffix(" mm")
            s.setValue(v)
            return s

        self.cw, self.ch = mm(88), mm(70)
        self.fw, self.fh = mm(70), mm(56)
        self.fl, self.ft = mm(14, 0), mm(5, 0)
        self.line = _auto_spin(0.2, 5, 0.1, 2, " pt")
        self.color = ColorButton("#1A1A1A", allow_auto=False)
        self.major = _auto_spin(0.5, 20, 0.5, 1, " pt")
        self.minor = _auto_spin(0.5, 20, 0.5, 1, " pt")
        self.tdir = _combo([("In", "in"), ("Out", "out"), ("Both", "both")])
        rows = [
            [("Mode", self.mode), ("Base font", self.base), ("Ticks", self.tdir)],
            [("Canvas W", self.cw), ("Canvas H", self.ch), ("Frame W", self.fw), ("Frame H", self.fh)],
            [("Frame left", self.fl), ("Frame top", self.ft), ("Frame line", self.line), ("Colour", self.color)],
            [("Major tick", self.major), ("Minor tick", self.minor)],
        ]
        for r, pairs in enumerate(rows):
            c = 0
            for label, w in pairs:
                g.addWidget(QLabel(label), r, c)
                span = 3 if w is self.mode else 1
                g.addWidget(w, r, c + 1, 1, span)
                c += 1 + span
        # F-019 (PI): a value applies when typed and confirmed (Enter / leaving the field / arrows), and the
        # Apply button applies everything at once; the line under it says what happened.
        self.apply_btn = QPushButton("Apply")
        self.apply_btn.setToolTip("apply all figure settings (Enter in a field does the same)")
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color: #8a4b00;")
        g.addWidget(self.apply_btn, 3, 7)
        g.addWidget(self.status, 4, 0, 1, 8)
        for w in (self.base, self.cw, self.ch, self.fw, self.fh, self.fl, self.ft, self.line, self.major, self.minor):
            w.setKeyboardTracking(False)          # "50" no longer fires "5" first
            w.valueChanged.connect(self._emit)
        self.mode.currentIndexChanged.connect(self._emit)
        self.tdir.currentIndexChanged.connect(self._emit)
        self.color.changed.connect(self._emit)
        self.apply_btn.clicked.connect(self._emit)
        self._sync_enabled()

    def _emit(self, *_):
        self._sync_enabled()
        self.changed.emit()

    def _sync_enabled(self):
        page = self.mode.currentData() == "page"
        for w in (self.cw, self.ch, self.fl, self.ft):
            w.setEnabled(page)

    def set_quiet(self, pairs):
        for w, v in pairs:
            w.blockSignals(True)
            w.setValue(v)
            w.blockSignals(False)

    def show_auto_canvas(self, canvas_mm, frame_mm, offsets_mm=None):
        """In frame mode the canvas and the frame position are computed: show them without firing signals,
        so switching to the page mode starts from a layout where everything fits."""
        if self.mode.currentData() == "frame":
            pairs = [(self.cw, canvas_mm[0]), (self.ch, canvas_mm[1])]
            if offsets_mm:
                pairs += [(self.fl, offsets_mm[0]), (self.ft, offsets_mm[1])]
            self.set_quiet(pairs)


# ====================================================================== axes grid
class AxesGrid(QGroupBox):
    """One grid for all axes: rows = property, columns = X | Y | Y right."""
    changed = Signal(str, dict)

    PROPS = ["Title", "Title font", "Scale", "From / To", "Step / minor", "Numbers / dec.", "Rev. / colour / gap", "|value|",
             "Ticks"]
    FORMATS = [("numbers: auto", None), ("0.001", "decimal"), ("1E−3", "sci"), ("10⁻³", "pow10")]

    def __init__(self):
        super().__init__("Axes")
        g = QGridLayout(self)
        g.setHorizontalSpacing(6)
        self.w: dict[str, dict] = {}
        self._timers: dict[str, QTimer] = {}
        self._column: dict[str, list] = {}          # every widget of one axis column (to hide Y right)
        self.tick_opts: dict[str, dict] = {}         # UI-01: what the Ticks dialog set, per axis
        self._grid = g
        for c, (name, key) in enumerate((("X", "x"), ("Y", "y"), ("Y right", "y2"))):
            head = QLabel(f"<b>{name}</b>")
            g.addWidget(head, 0, c + 1, alignment=Qt.AlignCenter)
            self._column[key] = [head]
            d = {
                "title": QLineEdit(),
                "scale": _combo([("Auto", None), ("Linear", "linear"), ("Log", "log"),
                                 ("Probability", "probability"), ("1/x", "reciprocal"),
                                 ("ln", "ln"), ("log2", "log2")]),
                "from": QLineEdit(), "to": QLineEdit(), "major": QLineEdit(),
                "minor": QSpinBox(), "decimals": QSpinBox(),
                "reverse": QCheckBox(), "color": ColorButton(None),
                "absolute": _combo([("auto", None), ("|value| on", True), ("off (signed)", False)]),
                "format": _combo(self.FORMATS), "numbers": QCheckBox("show"),
                "gap": _auto_spin(0, 40, 0.5, 1, " mm"),
                "ticks": QPushButton("Ticks…"),
                "tsize": QLineEdit(), "tbold": _combo(BOLD_CHOICES),   # UI-05
            }
            d["tsize"].setPlaceholderText("auto pt")
            d["tsize"].setToolTip("axis title size in pt (empty = rule value)")
            d["tbold"].setToolTip("axis title bold or regular (auto = the style: bold)")
            d["ticks"].setToolTip("direction, top/right ticks, number size and rotation, grid, custom ticks "
                                  "(Origin's axis dialog)")
            d["ticks"].clicked.connect(lambda _=False, k=key, n=name: self._ticks_dialog(k, n))
            self.tick_opts[key] = {}
            d["numbers"].setChecked(True)
            d["numbers"].setToolTip("tick numbers on this axis (off: ticks only)")
            d["format"].setToolTip("tick numbers as 0.001, 1E−3 (Origin's scientific) or 10⁻³; auto = 10ⁿ on log axes")
            d["gap"].setToolTip("distance from the frame to the axis title, mm (auto = rule value)")
            d["title"].setPlaceholderText("auto")
            for k in ("from", "to", "major"):
                d[k].setPlaceholderText("auto")
            for k in ("from", "to"):
                d[k].setToolTip("type a number and press Enter to fix this end; clear it for automatic")
            d["major"].setToolTip("major tick step (e.g. 1, 10, 100); on a log axis: decades between "
                                  "labels (1, 2, 3); clear it for automatic")
            d["minor"].setToolTip("minor ticks between majors")
            d["decimals"].setToolTip("decimals of tick labels")
            d["reverse"].setToolTip("reverse axis")
            for k, hi in (("minor", 9), ("decimals", 6)):
                d[k].setRange(-1, hi)
                d[k].setSpecialValueText("auto")
                d[k].setValue(-1)
            self.w[key] = d
            def pair(*ws):
                box = QWidget()
                h = QHBoxLayout(box)
                h.setContentsMargins(0, 0, 0, 0)
                h.setSpacing(3)
                for x in ws:
                    h.addWidget(x)
                return box
            cells = [d["title"], pair(d["tsize"], d["tbold"]), d["scale"], pair(d["from"], d["to"]), pair(d["major"], d["minor"]),
                     pair(d["format"], d["decimals"], d["numbers"]), pair(d["reverse"], d["color"], d["gap"]),
                     d["absolute"], d["ticks"]]
            for r, cell in enumerate(cells):
                g.addWidget(cell, r + 1, c + 1)
            self._column[key] += cells
            # F-029: typed values apply by themselves 0.7 s after the last key (Enter / leaving the box: at once)
            t = QTimer(self)
            t.setSingleShot(True)
            t.setInterval(700)
            t.timeout.connect(lambda k=key: self._emit(k))
            self._timers[key] = t
            for k2 in ("title", "from", "to", "major", "tsize"):
                d[k2].textEdited.connect(lambda _=None, tt=t: tt.start())
                d[k2].editingFinished.connect(lambda k=key, tt=t: (tt.stop(), self._emit(k)))
            d["format"].currentIndexChanged.connect(lambda _=0, k=key: self._emit(k))
            d["numbers"].toggled.connect(lambda _=False, k=key: self._emit(k))
            d["gap"].valueChanged.connect(lambda _=0, k=key: self._emit(k))
            d["gap"].setKeyboardTracking(False)
            d["scale"].currentIndexChanged.connect(lambda _=0, k=key: self._emit(k))
            d["absolute"].currentIndexChanged.connect(lambda _=0, k=key: self._emit(k))
            d["tbold"].currentIndexChanged.connect(lambda _=0, k=key: self._emit(k))
            d["minor"].valueChanged.connect(lambda _=0, k=key: self._emit(k))
            d["decimals"].valueChanged.connect(lambda _=0, k=key: self._emit(k))
            d["reverse"].toggled.connect(lambda _=False, k=key: self._emit(k))
            d["color"].changed.connect(lambda _=None, k=key: self._emit(k))
        self.preview = {}
        for c, key in enumerate(("x", "y", "y2")):
            lab = QLabel()
            lab.setTextFormat(Qt.RichText)
            lab.setStyleSheet("font-weight: bold;")
            self.preview[key] = lab
            self._column[key].append(lab)
            g.addWidget(lab, len(self.PROPS) + 1, c + 1, alignment=Qt.AlignCenter)
        g.addWidget(QLabel("Shown as"), len(self.PROPS) + 1, 0)
        self.notation = NotationBar()
        g.addWidget(self.notation, 0, 0)
        for r, prop in enumerate(self.PROPS):
            g.addWidget(QLabel(prop), r + 1, 0)
        g.setColumnStretch(1, 1)
        g.setColumnStretch(2, 1)
        g.setColumnStretch(3, 1)
        self.setToolTip("The Y right column appears when a column's role is 'Y (right)'.")
        self.show_right(False)

    def values(self, key) -> dict:
        d = self.w[key]
        lo, hi = _num(d["from"].text()), _num(d["to"].text())
        # F-020/F-029: one end typed -> the other end stays automatic (it follows the data)
        rng = None if (lo is None and hi is None) or (lo is not None and lo == hi) else (lo, hi)
        return {"title": d["title"].text().strip() or None,
                "scale": d["scale"].currentData(),
                "range": rng,
                "major": _num(d["major"].text()),
                "minor": None if d["minor"].value() < 0 else d["minor"].value(),
                "decimals": None if d["decimals"].value() < 0 else d["decimals"].value(),
                "reverse": d["reverse"].isChecked() or None,
                "color": d["color"].color,
                "absolute": d["absolute"].currentData(),
                "format": d["format"].currentData(),
                "tick_labels": None if d["numbers"].isChecked() else False,
                "title_offset_mm": _auto_value(d["gap"]),
                "title_size": _num(d["tsize"].text()), "title_bold": d["tbold"].currentData(),
                **{k: self.tick_opts[key].get(k) for k in TICK_KEYS}}

    def _ticks_dialog(self, key, name):
        dlg = TicksDialog(self, name, self.tick_opts[key])
        if dlg.exec():
            self.tick_opts[key] = {k: v for k, v in dlg.values().items() if v not in (None, "none")}
            self.w[key]["ticks"].setText(tick_summary(self.tick_opts[key]))
            self._emit(key)

    def _emit(self, key):
        d = self.w[key]
        bad = False
        for k in ("from", "to", "major", "tsize"):   # a number still being typed ("1e-") waits; a wrong one is red
            txt = d[k].text().strip()
            wrong = bool(txt) and _num(txt) is None
            d[k].setStyleSheet("border: 1px solid #c00;" if wrong else "")
            bad = bad or wrong
        if bad:
            return
        self.changed.emit(key, self.values(key))

    def set_values(self, key, a: dict):
        """F-029: the grid shows the settings in force (yours, a preset's, a re-opened figure's); automatic
        values stay grey placeholders. A box being typed in is left alone."""
        d = self.w[key]
        widgets = [x for x in d.values()]
        for x in widgets:
            x.blockSignals(True)
        try:
            def put(edit, val):
                if not edit.hasFocus():
                    edit.setText("" if val is None else (f"{val:g}" if isinstance(val, (int, float)) else str(val)))
            put(d["title"], a.get("title") if a.get("title_user") else None)
            self.tick_opts[key] = {k: a[k] for k in TICK_KEYS if a.get(k) not in (None, "none")}   # UI-01
            d["ticks"].setText(tick_summary(self.tick_opts[key]))
            rng = a.get("range")
            put(d["from"], rng[0] if rng else None)
            put(d["to"], rng[1] if rng else None)
            put(d["major"], a.get("major"))
            put(d["tsize"], a.get("title_size"))
            d["tbold"].setCurrentIndex(max(0, d["tbold"].findData(a.get("title_bold"))))
            d["scale"].setCurrentIndex(max(0, d["scale"].findData(a.get("scale"))))
            d["absolute"].setCurrentIndex(max(0, d["absolute"].findData(a.get("absolute"))))
            d["format"].setCurrentIndex(max(0, d["format"].findData(a.get("format"))))
            d["minor"].setValue(-1 if a.get("minor") is None else int(a["minor"]))
            d["decimals"].setValue(-1 if a.get("decimals") is None else int(a["decimals"]))
            d["reverse"].setChecked(bool(a.get("reverse")))
            d["numbers"].setChecked(a.get("tick_labels") is not False)
            gap = a.get("title_offset_mm")
            d["gap"].setValue(d["gap"].minimum() if gap is None else float(gap))
            d["color"].set_color(a.get("color"))
        finally:
            for x in widgets:
                x.blockSignals(False)

    CELL_ONLY = ("title", "major", "reverse", "numbers", "gap", "tsize", "tbold")   # what a colour map uses (U-001)

    def cells_mode(self, on: bool):
        """Colour maps (heatmap) have names, not a number scale: the rows that mean nothing there are greyed."""
        for key in ("x", "y"):
            for k, wdg in self.w[key].items():
                if k not in self.CELL_ONLY:
                    if wdg.property("tip0") is None:
                        wdg.setProperty("tip0", wdg.toolTip())
                    wdg.setEnabled(not on)
                    wdg.setToolTip("not used for colour maps" if on else wdg.property("tip0"))
            self.w[key]["major"].setPlaceholderText("every n-th name" if on else "auto")
            if on:                                   # cell positions (-0.5 ... n-0.5) mean nothing to the user
                for k in ("from", "to"):
                    self.w[key][k].setPlaceholderText("")

    def show_right(self, on: bool):
        """Y right only takes room when the figure has a right axis; X and Y get the width otherwise."""
        for wdg in self._column["y2"]:
            wdg.setVisible(on)
        self._grid.setColumnStretch(3, 1 if on else 0)

    def show_auto(self, key, axis, limits=None):
        """Placeholders show what the renderer chose automatically."""
        d = self.w[key]
        enabled = axis is not None
        if key == "y2":
            self.show_right(enabled)
        for wdg in d.values():
            wdg.setEnabled(enabled)
        if not enabled:
            self.preview[key].setText("")
            for k in ("title", "from", "to", "major"):
                d[k].setPlaceholderText("auto")
            return
        d["title"].setPlaceholderText(axis.title or "auto")
        self.preview[key].setText(to_html(axis.title))
        if limits:
            lo, hi = sorted(limits)
            d["from"].setPlaceholderText(f"{lo:g}")
            d["to"].setPlaceholderText(f"{hi:g}")

    def clear(self):
        for key in self.w:
            self.tick_opts[key] = {}
            self.w[key]["ticks"].setText("Ticks…")
        for d in self.w.values():
            for k in ("title", "from", "to", "major", "tsize"):
                d[k].blockSignals(True)
                d[k].clear()
                d[k].blockSignals(False)
            for k in ("scale", "absolute", "tbold"):
                d[k].blockSignals(True)
                d[k].setCurrentIndex(0)
                d[k].blockSignals(False)
            for k in ("minor", "decimals"):
                d[k].blockSignals(True)
                d[k].setValue(-1)
                d[k].blockSignals(False)
            d["reverse"].blockSignals(True)
            d["reverse"].setChecked(False)
            d["reverse"].blockSignals(False)
            d["color"].set_color(None)
            for k, reset in (("format", lambda w: w.setCurrentIndex(0)), ("numbers", lambda w: w.setChecked(True)),
                             ("gap", lambda w: w.setValue(w.minimum()))):
                d[k].blockSignals(True)
                reset(d[k])
                d[k].blockSignals(False)
            for k in ("from", "to", "major"):
                d[k].setStyleSheet("")


# ====================================================================== presets panel
class PresetPanel(QGroupBox):
    """F-014: pick a recipe, then drop a file; save the current figure as a preset or update one."""
    chosen = Signal(object)          # Preset or None (automatic)
    save_requested = Signal(str)     # name
    update_requested = Signal(str)   # name of the selected preset

    def __init__(self):
        super().__init__("Presets")
        v = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setTextElideMode(Qt.ElideRight)          # long names end in "...", full name in the tooltip
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        v.addWidget(self.list, 1)
        self.desc = QLabel()
        self.desc.setWordWrap(True)
        self.desc.setStyleSheet("color: #555;")
        v.addWidget(self.desc)
        self.problems = QLabel()                  # preset files that could not be used, with the reason
        self.problems.setWordWrap(True)
        self.problems.setStyleSheet("color: #8a4b00;")
        self.problems.setVisible(False)
        v.addWidget(self.problems)
        for text, fn in (("Save current as...", self._save), ("Update selected", self._update),
                         ("Delete selected", self._delete), ("Open preset folder", self._open)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            v.addWidget(b)
        self.items: list = []
        self.list.currentRowChanged.connect(self._pick)
        self.reload()

    def reload(self, select: str | None = None):
        self.list.blockSignals(True)
        self.list.clear()
        self.items = [(None, None, True)] + presets.available()
        bad = presets.problems()
        self.problems.setText("⚠ not used: " + "\n".join(bad) if bad else "")
        self.problems.setVisible(bool(bad))
        self.list.addItem("(automatic, no preset)")
        for pr, _, builtin in self.items[1:]:
            self.list.addItem(pr.name + ("" if not builtin else "  \u2022"))
            self.list.item(self.list.count() - 1).setToolTip(pr.name + (f"\n{pr.description}" if pr.description else ""))
        row = 0
        if select:
            row = next((i for i, (pr, _, _) in enumerate(self.items) if pr and pr.name == select), 0)
        self.list.setCurrentRow(row)
        self.list.blockSignals(False)
        self._describe(row)

    def current(self):
        r = self.list.currentRow()
        return self.items[r] if 0 <= r < len(self.items) else (None, None, True)

    def _describe(self, row):
        pr, path, builtin = self.items[row] if 0 <= row < len(self.items) else (None, None, True)
        self.desc.setText("Columns and look are detected automatically." if pr is None else
                          f"{pr.description or pr.name}" + ("\n(built-in)" if builtin else ""))

    def _pick(self, row):
        self._describe(row)
        self.chosen.emit(self.items[row][0] if 0 <= row < len(self.items) else None)

    def _save(self):
        name, ok = QInputDialog.getText(self, "Save preset", "Preset name (e.g. Transfer - our lab):")
        if ok and name.strip():
            self.save_requested.emit(name.strip())

    def _update(self):
        pr, _, builtin = self.current()
        if pr is None:
            return self._save()
        if builtin and QMessageBox.question(
                self, "Update preset", f"'{pr.name}' is built-in. Save your version in your preset folder "
                                       "(it will be used instead of the built-in)?") != QMessageBox.Yes:
            return
        self.update_requested.emit(pr.name)

    def _delete(self):
        pr, path, builtin = self.current()
        if pr is None or builtin:
            QMessageBox.information(self, "Delete preset", "Built-in presets cannot be deleted.")
            return
        if QMessageBox.question(self, "Delete preset", f"Delete your preset '{pr.name}'?") == QMessageBox.Yes:
            Path(path).unlink()
            self.reload()

    def _open(self):
        presets.USER_DIR.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(presets.USER_DIR)))


# ====================================================================== main window
class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None):
        super().__init__()
        self.session = session or Session()
        self.save_base: Path | None = None
        self.setWindowTitle(f"NCDL Plot {__version__}")
        self.setAcceptDrops(True)
        self.timer = QTimer(self, singleShot=True, interval=120)
        self.timer.timeout.connect(self.refresh)
        self._building = False
        self.undo_stack: list[dict] = []
        self.redo_stack: list[dict] = []
        self._last_push = 0.0
        self._build_menu()
        self._build_ui()
        self.resize(1500, 920)

    # ------------------------------------------------------------ menu bar ("window options")
    def _build_menu(self):
        mb = self.menuBar()
        f = mb.addMenu("&File")
        for text, key, fn in (("Open data...", QKeySequence.Open, self.open_dialog),
                              ("Open figure (.json)...", QKeySequence("Ctrl+Shift+O"), self.open_figure_dialog),
                              ("Save figure (.ncdl)", QKeySequence.Save, self.save_figure),
                              ("Save figure as... (.ncdl)", QKeySequence("Ctrl+Alt+S"), self.save_ncdl_dialog),
                              ("Export image (PNG / SVG / PDF)...", QKeySequence("Ctrl+Shift+S"), self.export_dialog),
                              ("Copy figure to clipboard", QKeySequence.Copy, self.copy_figure)):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(fn)
            f.addAction(a)
            self.addAction(a)
        b = QAction("Batch export with current settings...", self)
        b.setShortcut(QKeySequence("Ctrl+B"))
        b.setToolTip("many data files -> same frame, fonts, axes and plot styles (columns matched by quantity)")
        b.triggered.connect(self.batch_dialog)
        f.addAction(b)
        self.addAction(b)
        u = QAction("Open my folder (presets, importers, formats)", self)
        u.setToolTip("~/.ncdlplot: your presets, importer .py files and format .json files; kept on updates")
        u.triggered.connect(self.open_user_folder)
        f.addAction(u)
        f.addSeparator()
        q = QAction("Quit", self)
        q.setShortcut(QKeySequence.Quit)
        q.triggered.connect(self.close)
        f.addAction(q)
        e = mb.addMenu("&Edit")
        for text, key, fn in (("Undo", QKeySequence.Undo, self.undo), ("Redo", QKeySequence.Redo, self.redo),
                              ("Paste data from Excel", QKeySequence.Paste, lambda *_: self.paste_data())):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(fn)
            e.addAction(a)
            self.addAction(a)
        v = mb.addMenu("&View")
        for text, key, which in (("Toggle log Y", "L", "y"), ("Toggle log X", "Shift+L", "x")):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(lambda _=False, w=which: self.toggle_log(w))
            v.addAction(a)
            self.addAction(a)
        h = mb.addMenu("&Help")
        a = QAction("Shortcuts", self)
        a.triggered.connect(lambda: QMessageBox.information(
            self, "Shortcuts", "Ctrl+O open data\nCtrl+Shift+O open a saved figure (.json)\nCtrl+Z / Ctrl+Y undo / redo\n"
                               "Ctrl+S save figure (.ncdl: figure + data in one file)\n"
                               "Ctrl+Shift+S export image (PNG / SVG / PDF)\nCtrl+C copy figure\nCtrl+V paste cells copied in Excel\n"
                               "Ctrl+B batch export (many files, current settings)\nL / Shift+L toggle log Y / X\n"
                               "Drop a file (or Excel cells) on the window to open it"))
        h.addAction(a)

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        # left: figure panel + graph panel (scrolls)
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(6, 6, 6, 6)
        self.file_label = QLabel("Drop a data file here or press Ctrl+O")
        frow = QHBoxLayout()
        frow.addWidget(self.file_label, 1)
        self.sheet_combo = QComboBox()
        self.sheet_combo.setToolTip("worksheet of the Excel file")
        self.sheet_combo.setVisible(False)
        self.sheet_combo.activated.connect(self.on_sheet)
        frow.addWidget(self.sheet_combo)
        lv.addLayout(frow)
        self.figure_panel = FigurePanel()
        self.figure_panel.changed.connect(self.on_figure)
        lv.addWidget(self.figure_panel)

        graph = QWidget()
        gv = QVBoxLayout(graph)
        gv.setContentsMargins(0, 0, 0, 0)
        cols_box = QGroupBox("Data columns")
        cb = QVBoxLayout(cols_box)
        top = QHBoxLayout()
        self.formula_btn = QPushButton("ƒ(x) Formula columns...")
        self.formula_btn.setToolTip("New columns from other columns, e.g.  gm = grad(Id, Vg)   R = Vd/Id")
        self.formula_btn.clicked.connect(self.edit_formulas)
        self.swap_btn = QPushButton("X ↔ Y")
        self.swap_btn.clicked.connect(self.swap_xy)
        top.addWidget(QLabel("What each column is and how it is used"))
        top.addStretch()
        top.addWidget(self.formula_btn)
        top.addWidget(self.swap_btn)
        cb.addLayout(top)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Column", "Quantity", "Role", "What it is"])
        self.table.setColumnHidden(1, True)   # F-022 (PI): quantity stays automatic; changing it confused the plot
        hh = self.table.horizontalHeader()
        for col, mode in ((0, QHeaderView.Interactive), (1, QHeaderView.Fixed),
                          (2, QHeaderView.Fixed), (3, QHeaderView.Stretch)):   # F-031: room for "What it is"
            hh.setSectionResizeMode(col, mode)
        self.table.setColumnWidth(1, 118)   # cell widgets are not measured by ResizeToContents
        self.table.setColumnWidth(2, 96)
        self.table.setColumnWidth(3, 78)
        self.table.verticalHeader().setVisible(False)
        cb.addWidget(self.table)
        self.row_note = QLabel()            # F-032: no column is X -> say what X is
        self.row_note.setVisible(False)
        cb.addWidget(self.row_note)
        cb.addStretch()
        gv.addWidget(cols_box)
        self.axes = AxesGrid()
        self.axes.changed.connect(self.on_axis)
        gv.addWidget(self.axes)
        plots_box = QGroupBox("Plots (one row per plotted column)")
        pb = QVBoxLayout(plots_box)
        scope_row = QHBoxLayout()
        self.scope_box = _combo([("change: this row only", "row"),
                                 ("change: same column in every run (e.g. all I_D)", "column"),
                                 ("change: every curve of the same run (e.g. Run 1)", "run"),
                                 ("change: all rows", "all")])
        self.scope_box.setToolTip("F-030: settings changed in one row (show, type, colour, symbol, size, line, "
                                  "fit, More) go to these rows too; legend texts stay per row")
        scope_row.addWidget(self.scope_box)
        scope_row.addStretch()
        pb.addLayout(scope_row)
        self.plots = QTableWidget(0, 11)
        self.plots.setHorizontalHeaderLabels(["Show", "Plot", "Type", "Colour", "Symbol", "Fill", "Size",
                                              "Line", "Width", "Fit", "More"])
        self.plots.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.plots.verticalHeader().setVisible(False)
        self.plots.setItemDelegateForColumn(1, RichTextDelegate(self.plots))
        self.plots.itemChanged.connect(self.on_plot_label)
        pb.addWidget(self.plots)
        leg = QHBoxLayout()
        self.leg_show = _combo([("Legend: auto", None), ("Legend: on", True), ("Legend: off", False)])
        self.leg_loc = _combo([(x, "custom" if x.startswith("custom") else x) for x in LEGEND_LOCS])
        self.leg_loc.setToolTip("where the legend goes; 'custom (mm)' places its top-left corner at X, Y")
        self.leg_x, self.leg_y = QDoubleSpinBox(), QDoubleSpinBox()
        for sb, name in ((self.leg_x, "X"), (self.leg_y, "Y")):
            sb.setRange(-300.0, 300.0)
            sb.setDecimals(1)
            sb.setSingleStep(0.5)
            sb.setPrefix(f"{name} ")
            sb.setSuffix(" mm")
            sb.setKeyboardTracking(False)
            sb.setToolTip("legend box top-left corner, mm from the frame's top-left corner (X right, Y down); "
                          "shows the current place, editable with 'custom (mm)'")
            sb.valueChanged.connect(self.on_legend)
        self.leg_frame = QCheckBox("border")
        self.leg_frame.setChecked(True)
        self.leg_fill = _combo(LEGEND_FILLS)
        self.leg_fill.setToolTip("legend background: auto = white with a border, none without; none = transparent")
        self.leg_fill.currentIndexChanged.connect(self.on_legend)
        self.leg_ncol = QSpinBox()                       # O-026: columns, title, entries
        self.leg_ncol.setRange(1, 6)
        self.leg_ncol.setPrefix("columns ")
        self.leg_ncol.setToolTip("number of legend columns")
        self.leg_ncol.valueChanged.connect(self.on_legend)
        self.leg_title = QLineEdit()
        self.leg_title.setPlaceholderText("legend title")
        self.leg_title.setToolTip("text above the entries; x\u2082 / x\u00b2 / Greek buttons work here too")
        self.leg_title.setMaximumWidth(140)
        self.leg_title.editingFinished.connect(self.on_legend)
        self.leg_entries = QPushButton("Entries\u2026")
        self.leg_entries.setToolTip("show / hide and reorder the legend entries (names: Label column of Plots)")
        self.leg_entries.clicked.connect(self.edit_legend_entries)
        self.norm_box = _combo([("cells: counts", "none"), ("cells: row %", "row"), ("cells: % of all", "all")])
        self.norm_box.setToolTip("heatmap numbers: as in the file, % of each row (true class), or % of the total")
        self.norm_box.currentIndexChanged.connect(self.on_norm)
        self.norm_box.setVisible(False)
        self.palette_box = _combo(PALETTES)
        self.palette_box.setToolTip("one colour set for all curves (your own colour per curve: Colour column)")
        self.palette_box.currentIndexChanged.connect(self.on_palette)
        self.matrix_box = QCheckBox("heatmap (whole table)")
        self.matrix_box.setToolTip("show the table as a colour map: every number is a cell (PUF bit maps, arrays)")
        self.matrix_box.toggled.connect(self.on_matrix)
        self.cmap_box = _combo(CMAPS)
        self.cmap_box.currentIndexChanged.connect(self.on_heatmap_opts)
        self.cell_values = QCheckBox("numbers")
        self.cell_values.toggled.connect(self.on_heatmap_opts)
        self.cbar_box = QCheckBox("colour bar")
        self.cbar_box.toggled.connect(self.on_heatmap_opts)
        for w in (self.cmap_box, self.cell_values, self.cbar_box):
            w.setVisible(False)
        self.stack_box = QCheckBox("stack curves")
        self.stack_box.setToolTip("offset each curve above the previous one (spectra); y numbers hidden")
        self.stack_box.toggled.connect(self.on_stack)
        for w in (self.leg_show, self.leg_loc, self.leg_x, self.leg_y):
            leg.addWidget(w)
        leg.addStretch()
        pb.addLayout(leg)
        leg2 = QHBoxLayout()
        for w in (self.leg_frame, self.leg_fill, self.leg_ncol, self.leg_title, self.leg_entries, self.stack_box,
                  self.norm_box):
            leg2.addWidget(w)
        leg2.addStretch()
        pb.addLayout(leg2)
        leg3 = QHBoxLayout()
        for w in (self.palette_box, self.matrix_box, self.cmap_box, self.cell_values, self.cbar_box):
            leg3.addWidget(w)
        leg3.addStretch()
        pb.addLayout(leg3)
        pb.addStretch()
        self.leg_show.currentIndexChanged.connect(self.on_legend)
        self.leg_loc.currentIndexChanged.connect(self.on_legend)
        self.leg_frame.toggled.connect(self.on_legend)
        gv.addWidget(plots_box)
        ann_box = QGroupBox("Annotations (text, reference lines, shaded ranges, arrows)")
        ab = QVBoxLayout(ann_box)
        self.ann_list = QListWidget()
        self.ann_list.setMaximumHeight(110)
        self.ann_list.itemDoubleClicked.connect(lambda *_: self.edit_annotation())
        ab.addWidget(self.ann_list)
        row = QHBoxLayout()
        for kind, label in ANN_KINDS.items():
            b = QPushButton(f"+ {label}")
            b.clicked.connect(lambda _=False, k=kind: self.add_annotation(k))
            row.addWidget(b)
        for label, fn in (("Edit", self.edit_annotation), ("Delete", self.delete_annotation)):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        row.addStretch()
        ab.addLayout(row)
        gv.addWidget(ann_box)
        gv.addStretch()
        gscroll = QScrollArea()
        gscroll.setWidget(graph)
        gscroll.setWidgetResizable(True)
        lv.addWidget(gscroll, 1)
        self.gscroll = gscroll

        # right: preview with copy/save + bottom tabs
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(6, 6, 6, 6)
        bar = QHBoxLayout()
        self.info = QLabel()
        bar.addWidget(self.info)
        bar.addStretch()
        for text, tip, fn in (("Copy", "Copy figure to clipboard (Ctrl+C)", self.copy_figure),
                              ("Save", "Save the figure as one .ncdl file: figure + data (Ctrl+S)", self.save_figure),
                              ("Export...", "Save as PNG, SVG or PDF (Ctrl+Shift+S)", self.export_dialog)):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            bar.addWidget(b)
        self.zoom = QComboBox()
        self.zoom.addItems(["Fit", "100%", "150%", "200%"])
        self.zoom.setToolTip("100% = physical size, as in PowerPoint at 100%")
        self.zoom.currentIndexChanged.connect(lambda _: self.timer.start())
        bar.addWidget(self.zoom)
        rv.addLayout(bar)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background: white;")
        self.preview.setToolTip("double-click an axis title, the numbers, the legend or a curve to edit it")
        self.preview.installEventFilter(self)       # UI-02: Origin-style double-click to edit
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.preview)
        self.scroll.setWidgetResizable(True)
        rv.addWidget(self.scroll, 5)
        self.tabs = QTabWidget()
        self.messages = QListWidget()
        self.tabs.addTab(self.messages, "Checks")
        self.data_view = QTableWidget()
        self.tabs.addTab(self.data_view, "Data")
        self.info_view = QPlainTextEdit()          # B-031: instrument settings / file header lines
        self.info_view.setReadOnly(True)
        self.tabs.addTab(self.info_view, "File info")
        rv.addWidget(self.tabs, 2)

        self.preset_panel = PresetPanel()
        self.preset_panel.chosen.connect(self.on_preset)
        self.preset_panel.save_requested.connect(self.save_preset)
        self.preset_panel.update_requested.connect(self.save_preset)
        split = QSplitter()
        split.addWidget(self.preset_panel)
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([200, 760, 740])     # O-012: room for the plots table
        self.setCentralWidget(split)

    # ------------------------------------------------------------ file
    def open_dialog(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open data", "", DATA_FILTER)
        if p:
            self.load_file(p)

    def on_sheet(self, _=0):
        if self.session.path is not None:
            self.load_file(str(self.session.path), sheet=self.sheet_combo.currentText())

    def load_file(self, path, sheet=None):
        try:
            self.session.load(path, sheet)
        except Exception as e:  # unreadable file: say why, keep the window usable
            QMessageBox.warning(self, "Cannot read file", f"{Path(path).name}\n\n{e}")
            return
        self.save_base = None
        self.ncdl_path = None
        self.undo_stack.clear()
        self.redo_stack.clear()
        sheets = self.session.df.attrs.get("sheets", [])
        self.sheet_combo.blockSignals(True)
        self.sheet_combo.clear()
        self.sheet_combo.addItems(sheets)
        if sheets:
            self.sheet_combo.setCurrentText(self.session.df.attrs.get("sheet", sheets[0]))
        self.sheet_combo.setVisible(len(sheets) > 1)
        self.sheet_combo.blockSignals(False)
        self.update_file_label()
        self.axes.clear()
        self.populate_columns()
        self.populate_data()
        self.refresh(structure=True)
        self.sync_widgets()              # F-029: panels show the size/frame/axes actually used
        from ..io import importers
        imp = self.session.df.attrs.get("importer")
        if imp:
            self.messages.addItem(f"read with your importer: {imp}")
        for msg in importers.problems():          # user importer files that could not be used
            self.messages.addItem(f"⚠ importer skipped - {msg}")

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            p = urls[0].toLocalFile()
            self.load_figure(p) if p.lower().endswith((".json", ".ncdl", ".png")) else self.load_file(p)
        elif e.mimeData().hasText():          # cells dragged out of Excel
            self.paste_data(e.mimeData().text())

    def paste_data(self, text: str | None = None):
        """B-011: cells copied in Excel (Ctrl+C) -> Ctrl+V here -> plotted. The pasted table is kept as a
        file in ~/.ncdlplot/pasted so a saved figure can be re-opened later."""
        from ..io.loaders import save_pasted
        text = QApplication.clipboard().text() if text is None else text
        if not text or not text.strip():
            self.statusBar().showMessage("clipboard has no table text (copy cells in Excel first)", 6000)
            return None
        try:
            path = save_pasted(text)
        except ValueError as e:
            QMessageBox.warning(self, "Cannot read pasted cells", str(e))
            return None
        self.load_file(str(path))
        return path

    # ------------------------------------------------------------ data columns
    def populate_columns(self):
        self._building = True
        cols = self.session.columns
        self.table.clearContents()       # old combos must not linger under the new ones (seen after a reload)
        self.table.setRowCount(0)
        self.table.setRowCount(len(cols))
        for i, c in enumerate(cols):
            item = QTableWidgetItem(c.name)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 0, item)
            q = _combo(list((v, k) for k, v in QUANTITY_LABELS.items()), self.session.quantity(c.name))
            q.setEditable(True)  # F-012: any quantity name, e.g. "Mobility" or "Resistance x Area"
            cur = self.session.quantity(c.name)
            if q.findData(cur) < 0:
                q.setEditText(cur)
            q.setToolTip("pick a quantity or type your own")
            q.lineEdit().editingFinished.connect(lambda col=c.name, w=q: self.on_quantity(col, w.currentText()))
            q.activated.connect(lambda _=0, col=c.name, w=q: self.on_quantity(col, w.currentText()))
            self.table.setCellWidget(i, 1, q)
            r = _combo([(ROLE_LABELS[k], k) for k in ROLES], self.session.roles.get(c.name, "none"))
            r.currentIndexChanged.connect(lambda _=0, col=c.name, w=r: self.on_role(col, w.currentData()))
            self.table.setCellWidget(i, 2, r)
            why, tip = column_meaning(c, self.session.df, c.name in self.session.formulas)
            g = QTableWidgetItem(why)
            g.setToolTip(tip)
            item.setToolTip(tip)
            g.setFlags(g.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 3, g)
        self.table.setFixedHeight(min(28 + 30 * len(cols), 240))
        fm = self.table.fontMetrics()
        self.table.setColumnWidth(0, min(max([fm.horizontalAdvance(c.name) + 18 for c in cols] + [90]), 220))
        self._building = False
        self.update_row_note()

    def update_row_note(self):
        """F-032: with no X column the curves are drawn against the row index; say so under the table."""
        name = self.session.row_x() if any(v == "y" for v in self.session.roles.values()) else None
        self.row_note.setText(f"X: {name} (row index)" if name else "")
        self.row_note.setVisible(bool(name) and not getattr(self.session, "heatmap", False))

    def sync_roles(self):
        self._building = True
        for i, c in enumerate(self.session.columns):
            w = self.table.cellWidget(i, 2)
            w.blockSignals(True)
            w.setCurrentIndex(w.findData(self.session.roles.get(c.name, "none")))
            w.blockSignals(False)
        self._building = False
        self.update_row_note()

    def on_role(self, col, role):
        if self._building:
            return
        was_heatmap = getattr(self.session, "heatmap", False)
        self.push_undo()
        self.session.set_role(col, role)
        self.sync_roles()
        if was_heatmap:
            self.update_file_label()
        self.refresh(structure=True)

    def on_quantity(self, col, q):
        if self._building:
            return
        self.push_undo()
        self.session.set_quantity(col, q)
        self.refresh(structure=True)

    def swap_xy(self):
        self.push_undo()
        self.session.swap_xy()
        self.sync_roles()
        self.axes.clear()
        self.refresh(structure=True)

    def edit_formulas(self):
        from ..io.formulas import identifiers
        if self.session.path is None:
            return
        names = ", ".join(sorted({i for c in self.session.columns if c.name not in self.session.formulas
                                  for i in identifiers(c.name)[:1]}))
        text = "\n".join(f"{k} = {v}" for k, v in self.session.formulas.items())
        help_ = ("One per line:  name = expression\n"
                 f"Columns: {names}\n"
                 "Functions: abs sqrt log log10 exp grad(y, x) diff mean min max where\n"
                 "e.g.  gm = grad(Id, Vg)     Id_uA = Id*1e6     R = Vd/Id")
        while True:
            text, ok = QInputDialog.getMultiLineText(self, "Formula columns", help_, text)
            if not ok:
                return
            try:
                from ..io.formulas import parse_lines
                self.session.set_formulas(parse_lines(text))
                break
            except Exception as e:  # show the error and let the user fix the text
                QMessageBox.warning(self, "Formula error", str(e))
        self.populate_columns()
        self.populate_data()
        self.refresh(structure=True)

    def populate_data(self):
        df = self.session.df
        info = [f"{df.attrs.get('instrument')}"] if df.attrs.get("instrument") else []
        info += list(df.attrs.get("info") or df.attrs.get("preamble") or [])
        self.info_view.setPlainText("\n".join(str(x) for x in info) or "(no header lines in this file)")
        n = min(len(df), 200)
        self.data_view.setColumnCount(len(df.columns))
        self.data_view.setRowCount(n)
        self.data_view.setHorizontalHeaderLabels([str(c) for c in df.columns])
        for i in range(n):
            for j, v in enumerate(df.iloc[i]):
                self.data_view.setItem(i, j, QTableWidgetItem(f"{v:.6g}" if isinstance(v, (int, float)) else str(v)))

    # ------------------------------------------------------------ plots table (Origin Plot Details)
    def populate_plots(self):
        spec = self.session.spec
        if spec is None:
            return
        self._building = True
        self.plots.clearContents()
        self.plots.setRowCount(0)
        self.plots.setRowCount(len(spec.series))
        for i, s in enumerate(spec.series):
            key = series_key(s)
            show = QCheckBox()
            show.setChecked(s.visible)
            show.toggled.connect(lambda v, k=key: self.on_series(k, visible=v))
            self.plots.setCellWidget(i, 0, show)
            item = QTableWidgetItem(s.label or s.y)
            item.setData(Qt.UserRole, key)
            item.setToolTip(f"{key}{'  (right axis)' if s.axis == 'right' else ''}\n"
                            "double-click to edit the legend text, e.g. V_{G} = 1 V")
            self.plots.setItem(i, 1, item)
            shown_kind = s.kind
            if s.kind == "box":
                shown_kind = "box-col" if s.box_group == "series" else ("box+pts" if s.box_points else "box")
            kind = _combo(KINDS, ("hist%" if s.stat == "hist" and s.hist_norm == "percent" else s.stat)
                          if s.stat != "none" else shown_kind)
            kind.currentIndexChanged.connect(lambda _=0, k=key, w=kind: self.on_kind(k, w.currentData()))
            self.plots.setCellWidget(i, 2, kind)
            col = ColorButton(s.color, allow_auto=False)
            col.changed.connect(lambda c, k=key: self.on_series(k, color=c))
            self.plots.setCellWidget(i, 3, col)
            mk = _combo(MARKERS, s.marker)
            mk.currentIndexChanged.connect(lambda _=0, k=key, w=mk: self.on_series(k, marker=w.currentData()))
            self.plots.setCellWidget(i, 4, mk)
            fill = _combo(FILLS, s.marker_fill if s.marker_fill != "none" else "white")
            fill.currentIndexChanged.connect(lambda _=0, k=key, w=fill: self.on_series(k, marker_fill=w.currentData()))
            self.plots.setCellWidget(i, 5, fill)
            size = _auto_spin(1, 20, 0.5, 1)
            if s.marker_size is not None:
                size.setValue(s.marker_size)
            size.valueChanged.connect(lambda _=0, k=key, w=size: self.on_series(k, marker_size=_auto_value(w)))
            self.plots.setCellWidget(i, 6, size)
            ls = _combo(LINES, s.line_style if isinstance(s.line_style, str) else "solid")
            ls.currentIndexChanged.connect(lambda _=0, k=key, w=ls: self.on_series(k, line_style=w.currentData()))
            self.plots.setCellWidget(i, 7, ls)
            lw = _auto_spin(0.2, 8, 0.1, 1)
            if s.line_width is not None:
                lw.setValue(s.line_width)
            lw.valueChanged.connect(lambda _=0, k=key, w=lw: self.on_series(k, line_width=_auto_value(w)))
            self.plots.setCellWidget(i, 8, lw)
            fit = _combo(FITS, s.fit or "")
            fit.setToolTip("least-squares fit, drawn dashed; parameters in a box on the figure and in Checks")
            fit.currentIndexChanged.connect(lambda _=0, k=key, w=fit, row=i: self.on_fit(k, w.currentData(), row))
            self.plots.setCellWidget(i, 9, fit)
            more = QPushButton("…")
            more.setToolTip("line joining (straight / spline / step), symbol outline colour, error bars or band")
            more.clicked.connect(lambda _=False, k=key: self.series_more(k))
            self.plots.setCellWidget(i, 10, more)
        self.plots.resizeColumnsToContents()
        fm = self.plots.horizontalHeader().fontMetrics()
        for c in range(self.plots.columnCount()):   # widget columns: as wide as their widgets need
            ws = [self.plots.cellWidget(r, c) for r in range(self.plots.rowCount())]
            ws = [w.sizeHint().width() for w in ws if w is not None]
            if ws and c != 1:
                head = fm.horizontalAdvance(self.plots.horizontalHeaderItem(c).text()) + 14
                self.plots.setColumnWidth(c, max(max(ws), head))
        self.plots.horizontalHeader().setMinimumSectionSize(28)
        # O-012: the curve name must stay readable (it was cut to "I_D, R"): at least 130 px or its text
        names = [self.plots.item(r, 1).text() for r in range(self.plots.rowCount()) if self.plots.item(r, 1)]
        need = max([fm.horizontalAdvance(plain(t)) + 16 for t in names] + [130])
        self.plots.horizontalHeader().setSectionResizeMode(1, QHeaderView.Interactive)
        self.plots.setColumnWidth(1, min(need, 220))
        self.plots.setFixedHeight(min(28 + 32 * len(spec.series), 330))
        self._building = False

    def on_plot_label(self, item):
        if self._building or item.column() != 1:
            return
        self.push_undo()
        self.session.set_series(item.data(Qt.UserRole), label=item.text().strip() or None)
        self.timer.start()

    def on_kind(self, key, value):
        if value in BOX_KINDS:
            group, pts = BOX_KINDS[value]
            self.on_series(key, kind="box", stat=None, box_group=group, box_points=pts)
            self.refresh(structure=True)
            return
        kind, stat, norm = STAT_KINDS.get(value, (value, None, None))
        was_stat = any(s.stat != "none" for s in self.session.spec.series) if self.session.spec else False
        self.on_series(key, kind=kind, stat=stat, **({"hist_norm": norm} if norm else {}))
        if stat or was_stat:     # axes swap meaning: rebuild titles and the plots table
            self.refresh(structure=True)

    def on_fit(self, key, model, row):
        """B-014: a fitted line+symbol series shows its symbols only, so the fit line is not hidden."""
        if self._building:
            return
        self.push_undo()
        model = model or None
        kw = dict(fit=model, fit_text=True if model else None)
        kind_box = self.plots.cellWidget(row, 2)
        if model and kind_box is not None and kind_box.currentData() == "line+symbol":
            kw["kind"] = "scatter"
            self._building = True
            kind_box.setCurrentIndex(kind_box.findData("scatter"))
            self._building = False
        for k in self._scope_keys(key):
            self.session.set_series(k, **kw)
        self._after_series_change()

    def on_series(self, key, **kw):
        if self._building:
            return
        self.push_undo()
        for k in self._scope_keys(key):
            self.session.set_series(k, **kw)
        self._after_series_change()

    def _scope_keys(self, key) -> list[str]:
        """F-030: the rows a change goes to - this row, the same column in every run, the same run, or all."""
        spec = self.session.spec
        scope = self.scope_box.currentData() if hasattr(self, "scope_box") else "row"
        if spec is None or scope == "row":
            return [key]
        me = next((s for s in spec.series if series_key(s) == key), None)
        if me is None:
            return [key]
        run = tuple((c.col, str(c.value)) for c in me.where)
        pick = {"column": lambda s: s.y == me.y,
                "run": lambda s: tuple((c.col, str(c.value)) for c in s.where) == run,
                "all": lambda s: True}[scope]
        return [series_key(s) for s in spec.series if pick(s)] or [key]

    def _after_series_change(self):
        if self.scope_box.currentData() == "row":
            self.timer.start()
        else:                                    # other rows changed too: rebuild the table to show them
            self.refresh(structure=True)

    # ------------------------------------------------------------ figure panel / axes / legend
    def on_figure(self):
        self.push_undo()
        fp = self.figure_panel
        fp.status.setText("")
        try:
            if fp.mode.currentData() == "page":
                cw, ch, fw, fh, fl, ft = (fp.cw.value(), fp.ch.value(), fp.fw.value(), fp.fh.value(),
                                          fp.fl.value(), fp.ft.value())
                if fl + fw > cw or ft + fh > ch:
                    # F-019: a canvas smaller than the frame shrinks the frame (offsets and the far margins kept)
                    old = self.session.size
                    rm, bm = ((old.margins_mm[1], old.margins_mm[2]) if old.mode == "canvas" and old.margins_mm
                              else (5.0, 12.0))
                    fl, ft = min(fl, cw * 0.3), min(ft, ch * 0.3)
                    nfw, nfh = max(5.0, min(fw, cw - fl - max(rm, 2.0))), max(5.0, min(fh, ch - ft - max(bm, 2.0)))
                    fp.set_quiet([(fp.fw, nfw), (fp.fh, nfh), (fp.fl, fl), (fp.ft, ft)])
                    fp.status.setText(f"Frame made {nfw:.1f} x {nfh:.1f} mm to fit the {cw:g} x {ch:g} mm canvas.")
                    fw, fh = nfw, nfh
                self.session.set_page((cw, ch), (fw, fh), fl, ft)
                self.session.size = self.session.size.model_copy(update={"base_pt": fp.base.value()})
            else:
                self.session.set_frame_mode((fp.fw.value(), fp.fh.value()), fp.base.value())
        except ValueError as e:
            fp.status.setText(f"⚠ {e}")
            self.messages.clear()
            self.messages.addItem(f"⚠ {e}")
            return
        self.session.set_frame(line_width=_auto_value(fp.line), color=fp.color.color,
                               major_len=_auto_value(fp.major), minor_len=_auto_value(fp.minor),
                               tick_dir=fp.tdir.currentData())
        self.timer.start()

    def on_axis(self, key, values):
        self.push_undo()
        self.session.set_axis(key, **values)
        self.timer.start()

    def toggle_log(self, which):
        sc = self.axes.w[which]["scale"]
        cur = self.session.spec.x.scale if (which == "x" and self.session.spec) else \
            (self.session.spec.y.scale if self.session.spec else "linear")
        sc.setCurrentIndex(sc.findData("linear" if cur == "log" else "log"))

    def on_norm(self, *_):
        if self._building:
            return
        self.push_undo()
        self.session.heatmap_norm = self.norm_box.currentData()
        self.timer.start()

    def on_palette(self, *_):
        """O-004: one colour set for every curve; colours picked per curve before are dropped."""
        if self._building:
            return
        self.push_undo()
        pal = self.palette_box.currentData()
        self.session.palette = None if pal == "auto" else pal
        for st in self.session.series_style.values():
            st.pop("color", None)
        self.refresh(structure=True)

    def on_matrix(self, on):
        if self._building:
            return
        self.push_undo()
        self.session.heatmap = bool(on)
        if on:
            self.session.heatmap_opts["force"] = True
        else:
            self.session.heatmap_opts.pop("force", None)
            self.session.fixed = None
            if not any(v in ("y", "y2") for v in self.session.roles.values()):
                # U-001: a bare matrix has no Y yet - plot every column against the row number, as Origin would
                for col in self.session.roles:
                    self.session.roles[col] = "y"
                self.sync_roles()
        self.update_file_label()
        self.refresh(structure=True)

    def on_heatmap_opts(self, *_):
        if self._building:
            return
        self.push_undo()
        self.session.heatmap_opts.update(cmap=self.cmap_box.currentData(), values=self.cell_values.isChecked(),
                                         colorbar=self.cbar_box.isChecked())
        self.timer.start()

    def on_stack(self, on):
        if self._building:
            return
        self.push_undo()
        self.session.stack = bool(on)
        self.timer.start()

    def on_legend(self, *_):
        if self._building:
            return
        vis, loc = self.leg_show.currentData(), self.leg_loc.currentData()
        fill = self.leg_fill.currentData()
        if fill == "pick":                       # a colour of one's own -> becomes an entry of the list
            c = QColorDialog.getColor(QColor("#ffffff"), self, "Legend background")
            self._building = True
            if c.isValid():
                fill = c.name()
                self.leg_fill.insertItem(self.leg_fill.count() - 1, f"fill: {fill}", fill)
                self.leg_fill.setCurrentIndex(self.leg_fill.count() - 2)
            else:
                fill = self.session.legend.get("fill")
                self.leg_fill.setCurrentIndex(max(0, self.leg_fill.findData(fill)))
            self._building = False
        if loc == "custom" and self.sender() is self.leg_loc:
            boxes = self.session.result.legends_mm if self.session.result else []
            if boxes:                             # start from where the legend is now
                self._building = True
                self.leg_x.setValue(boxes[0][0])
                self.leg_y.setValue(boxes[0][1])
                self._building = False
        d = {}
        if vis is not None:
            d["visible"] = vis
        if loc == "custom":
            d["pos_mm"] = (round(self.leg_x.value(), 2), round(self.leg_y.value(), 2))
        elif loc != "auto":
            d["loc"] = loc
        if not self.leg_frame.isChecked():
            d["frame"] = False
        if fill is not None:
            d["fill"] = fill
        if self.leg_ncol.value() != 1:
            d["ncol"] = self.leg_ncol.value()
        if self.leg_title.text().strip():
            d["title"] = self.leg_title.text().strip()
        for k in ("frame_color", "frame_width", "hide", "order"):  # kept from a preset / figure file / Entries
            if k in self.session.legend:
                d[k] = self.session.legend[k]
        if d == self.session.legend:             # e.g. leaving the title field unchanged
            return
        self.push_undo()
        self.session.legend = d
        self.timer.start()

    def edit_legend_entries(self):
        states = self.session.legend_entry_states()
        if not states:
            return
        dlg = LegendEntriesDialog(states, self)
        if dlg.exec() != QDialog.Accepted:
            return
        self.push_undo()
        self.session.set_legend_entries(dlg.states())
        self.refresh()

    # ------------------------------------------------------------ annotations (O-003)
    def populate_annotations(self):
        self.ann_list.clear()
        for kind in ANN_KINDS:
            for i, d in enumerate(self.session.annotations.get(kind, [])):
                it = QListWidgetItem(ann_summary(kind, d))
                it.setData(Qt.UserRole, (kind, i))
                self.ann_list.addItem(it)

    def add_annotation(self, kind, d=None):
        if self.session.path is None:
            return
        dlg = AnnotationDialog(kind, d or self._default_annotation(kind), self)
        if dlg.exec() != QDialog.Accepted or dlg.result_dict is None:
            return
        self.push_undo()
        self.session.annotations.setdefault(kind, []).append(dlg.result_dict)
        self.populate_annotations()
        self.refresh()

    def _default_annotation(self, kind) -> dict:
        """Start values that land inside the current figure."""
        lim = self.session.result.limits if self.session.result else {}
        x0, x1 = lim.get("x", (0.0, 1.0))
        if kind == "ref_lines":
            return {"axis": "x", "value": round((x0 + x1) / 2, 6)}
        if kind == "shades":
            return {"axis": "x", "range": (x0 + 0.4 * (x1 - x0), x0 + 0.6 * (x1 - x0))}
        if kind == "arrows":
            return {"coords": "mm", "start": (20.0, 15.0), "end": (30.0, 25.0)}
        return {"coords": "mm", "pos": (4.0, 3.0)}

    def edit_annotation(self):
        it = self.ann_list.currentItem()
        if it is None:
            return
        kind, i = it.data(Qt.UserRole)
        dlg = AnnotationDialog(kind, self.session.annotations[kind][i], self)
        if dlg.exec() != QDialog.Accepted or dlg.result_dict is None:
            return
        self.push_undo()
        self.session.annotations[kind][i] = dlg.result_dict
        self.populate_annotations()
        self.refresh()

    def delete_annotation(self):
        it = self.ann_list.currentItem()
        if it is None:
            return
        kind, i = it.data(Qt.UserRole)
        self.push_undo()
        del self.session.annotations[kind][i]
        self.populate_annotations()
        self.refresh()

    def series_more(self, key):
        """O-007/008/009: the less common curve settings in one small dialog."""
        s = next((x for x in self.session.spec.series if series_key(x) == key), None)
        if s is None:
            return
        dlg = SeriesMoreDialog(s, [str(c) for c in self.session.df.columns], self)
        if dlg.exec() != QDialog.Accepted:
            return
        self.on_series(key, **dlg.values())

    def _sync_legend_controls(self, spec, res):
        """Legend widgets show the figure's legend (also after a preset or a figure file)."""
        L = spec.legends[0] if spec.legends else None
        lg = self.session.legend
        self.leg_show.setCurrentIndex(self.leg_show.findData(lg["visible"]) if "visible" in lg else 0)
        custom = L is not None and L.pos_mm is not None
        self.leg_loc.setCurrentIndex(self.leg_loc.findData("custom" if custom else (L.loc if L else "auto")))
        box = res.legends_mm[0] if res.legends_mm else None
        if custom:
            self.leg_x.setValue(L.pos_mm[0])
            self.leg_y.setValue(L.pos_mm[1])
        elif box:
            self.leg_x.setValue(box[0])
            self.leg_y.setValue(box[1])
        for sb in (self.leg_x, self.leg_y):
            sb.setEnabled(custom)
        self.leg_frame.setChecked(L.frame if L else True)
        fill = L.fill if L else None
        i = self.leg_fill.findData(fill)
        if i < 0:
            self.leg_fill.insertItem(self.leg_fill.count() - 1, f"fill: {fill}", fill)
            i = self.leg_fill.count() - 2
        self.leg_fill.setCurrentIndex(i)
        self.leg_ncol.setValue(L.ncol if L else 1)
        if not self.leg_title.hasFocus():
            self.leg_title.setText((L.title or "") if L else "")
        n_hidden = sum(not on for _, on in self.session.legend_entry_states())
        self.leg_entries.setText(f"Entries ({n_hidden} hidden)" if n_hidden else "Entries\u2026")
        self.leg_entries.setEnabled(bool(self.session.legend_labels))

    # ------------------------------------------------------------ render
    def preview_dpi(self) -> float:
        scr = self.screen() or QApplication.primaryScreen()
        return (scr.logicalDotsPerInch() if scr else 96.0) * self.devicePixelRatioF()

    # ------------------------------------------------------------ UI-02: double-click the preview to edit
    def eventFilter(self, obj, ev):
        if obj is getattr(self, "preview", None) and ev.type() == QEvent.MouseButtonDblClick:
            self.on_preview_double_click(ev.position().toPoint())
            return True
        return super().eventFilter(obj, ev)

    def on_preview_double_click(self, pos):
        pm = self.preview.pixmap()
        if pm is None or pm.isNull():
            return
        dpr = pm.devicePixelRatio() or 1.0
        pw, ph = pm.width() / dpr, pm.height() / dpr
        ox, oy = (self.preview.width() - pw) / 2, (self.preview.height() - ph) / 2
        fx, fy = (pos.x() - ox) / pw, 1 - (pos.y() - oy) / ph
        if 0 <= fx <= 1 and 0 <= fy <= 1:
            self.go_to(self.preview_hit(fx, fy))

    def preview_hit(self, fx: float, fy: float):
        """What is under a point of the figure (fractions from the bottom-left): ('legend', None),
        ('title', 'x'), ('numbers', 'y'), ('series', index) or None."""
        res = self.session.result
        if res is None:
            return None
        from matplotlib.backend_bases import MouseEvent
        from matplotlib.transforms import Bbox
        fig = res.fig
        r = fig.canvas.get_renderer()
        px, py = fx * fig.bbox.width, fy * fig.bbox.height

        def inside(bb, pad=3.0):
            return bb.x0 - pad <= px <= bb.x1 + pad and bb.y0 - pad <= py <= bb.y1 + pad
        axes = [(res.ax, "x", "y")] + ([(res.ax2, None, "y2")] if res.ax2 is not None else [])
        from matplotlib.legend import Legend
        legends = list(fig.legends) + [c for a, _, _ in axes for c in a.get_children() if isinstance(c, Legend)]
        if any(lg.get_visible() and inside(lg.get_window_extent(r)) for lg in legends):
            return ("legend", None)
        for a, xk, yk in axes:
            for key, lab in ((xk, a.xaxis.label), (yk, a.yaxis.label)):
                if key and lab.get_text() and inside(lab.get_window_extent(r)):
                    return ("title", key)
        for a, xk, yk in axes:
            for key, axis in ((xk, a.xaxis), (yk, a.yaxis)):
                bbs = [t.get_window_extent(r) for t in axis.get_ticklabels() if t.get_visible() and t.get_text()]
                if key and bbs and inside(Bbox.union(bbs)):
                    return ("numbers", key)
        ev = MouseEvent("button_press_event", fig.canvas, px, py)
        for a, _, _ in reversed(axes):
            for c in reversed(a.get_children()):
                si = getattr(c, "_ncdl_series", None)
                if si is None or not c.get_visible():
                    continue
                try:
                    hit = c.contains(ev)[0]
                except Exception:
                    hit = False
                if hit:
                    return ("series", si)
        return None

    def go_to(self, hit):
        """Jump to the control of what was double-clicked and flash it."""
        if hit is None:
            self.statusBar().showMessage("double-click an axis title, the numbers, the legend or a curve", 4000)
            return
        kind, key = hit
        if kind == "legend":
            target = self.leg_loc
        elif kind == "title":
            target = self.axes.w[key]["title"]
        elif kind == "numbers":
            target = self.axes.w[key]["from"] if self.axes.w[key]["from"].isEnabled() else self.axes.w[key]["major"]
        else:
            if 0 <= key < self.plots.rowCount():
                self.plots.selectRow(key)
                self.plots.scrollToItem(self.plots.item(key, 1) or self.plots.item(key, 0))
            target = self.plots
        self.gscroll.ensureWidgetVisible(target, 20, 40)
        target.setFocus()
        if isinstance(target, QLineEdit):
            target.selectAll()
        old = target.styleSheet()
        if target is not self.plots:
            target.setStyleSheet(old + "background: #fff3b0;")
            QTimer.singleShot(1200, lambda t=target, o=old: t.setStyleSheet(o))
        self.statusBar().showMessage({"legend": "legend", "title": "axis title", "numbers": "axis range and ticks",
                                      "series": "this curve in Plots"}[kind], 3000)

    def refresh(self, structure: bool = False):
        if self.session.path is None:
            return
        self.messages.clear()
        try:
            res = self.session.render()
            screen_dpi = self.preview_dpi()
            zoom = self.zoom.currentText()
            if zoom == "Fit":  # largest size that fits the preview area
                vp = self.scroll.viewport().size()
                w_in, h_in = res.canvas_mm[0] / 25.4, res.canvas_mm[1] / 25.4
                dpr = self.devicePixelRatioF()
                f = max(min((vp.width() - 20) * dpr / (w_in * screen_dpi),
                            (vp.height() - 20) * dpr / (h_in * screen_dpi)), 0.2)
                zoom_txt = f"fit ({f * 100:.0f}%)"
            else:
                f = float(zoom.rstrip("%")) / 100
                zoom_txt = zoom
            png = self.session.png(screen_dpi * f)
        except Exception as e:  # show the problem, keep the last good preview
            self.messages.addItem(f"⚠ {e}")
            return
        pm = QPixmap()
        pm.loadFromData(png, "PNG")
        pm.setDevicePixelRatio(self.devicePixelRatioF())
        self.preview.setPixmap(pm)
        self.info.setText(f"frame {res.frame_mm[0]:.1f} × {res.frame_mm[1]:.1f} mm · canvas "
                          f"{res.canvas_mm[0]:.1f} × {res.canvas_mm[1]:.1f} mm · "
                          f"{self.session.size.base_pt:g} pt · {zoom_txt}")
        spec = self.session.spec
        for key in ("x", "y", "y2"):
            self.axes.set_values(key, self.session.axis.get(key, {}))
        self.axes.show_auto("x", spec.x, res.limits.get("x"))
        self.axes.show_auto("y", spec.y, res.limits.get("y"))
        self.axes.show_auto("y2", spec.y2, res.limits.get("y2"))
        self.axes.cells_mode(spec.heatmap is not None)
        try:
            pos = res.ax.get_position()                 # frame position in figure fractions
            offs = (pos.x0 * res.canvas_mm[0], (1 - pos.y1) * res.canvas_mm[1])
        except Exception:  # noqa: BLE001
            offs = None
        self.figure_panel.show_auto_canvas(res.canvas_mm, res.frame_mm, offs)
        clipped = [w for w in res.warnings if "outside the canvas" in w]
        if clipped and self.figure_panel.mode.currentData() == "page":
            self.figure_panel.status.setText("⚠ " + "; ".join(clipped))
        elif self.figure_panel.status.text().startswith("⚠"):
            self.figure_panel.status.setText("")
        if structure or self.plots.rowCount() != len(spec.series):
            self.populate_plots()
        if self.ann_list.count() != sum(len(v) for v in self.session.annotations.values()) or structure:
            self.populate_annotations()
        self._building = True
        self.stack_box.setChecked(any(s.y_offset for s in spec.series))
        hm = spec.heatmap is not None
        self.norm_box.setVisible(hm)
        for w in (self.leg_show, self.leg_loc, self.leg_x, self.leg_y, self.leg_frame, self.leg_fill, self.stack_box,
                  self.palette_box, self.leg_ncol, self.leg_title, self.leg_entries):
            w.setVisible(not hm)
        for w in (self.cmap_box, self.cell_values, self.cbar_box):
            w.setVisible(hm)
        self.matrix_box.setChecked(hm)
        self.palette_box.setCurrentIndex(max(0, self.palette_box.findData(self.session.palette or "auto")))
        if hm:
            self.norm_box.setCurrentIndex(self.norm_box.findData(spec.heatmap.normalize))
            i = self.cmap_box.findData(spec.heatmap.cmap)
            if i < 0:
                self.cmap_box.addItem(f"map: {spec.heatmap.cmap}", spec.heatmap.cmap)
                i = self.cmap_box.count() - 1
            self.cmap_box.setCurrentIndex(i)
            self.cell_values.setChecked(spec.heatmap.values)
            self.cbar_box.setChecked(spec.heatmap.colorbar)
        else:
            self._sync_legend_controls(spec, res)
        self._building = False
        problems = [w for w in res.warnings if "Arial" not in w] + [f"overlap: {o}" for o in res.overlaps]
        for p in problems:
            self.messages.addItem(f"⚠ {p}")
        if not problems:
            self.messages.addItem("✓ no overlaps, all tick labels inside the axes")
        try:                 # B-041: transistor numbers for current-vs-voltage curves
            for name, txt in self.session.device_numbers():
                self.messages.addItem(f"▸ {plain(name)}: {txt}")
        except Exception:    # noqa: BLE001 - a helper line must never break the preview
            pass
        for f in res.fits:   # B-014 parameter table (copy from here into the paper / SI)
            pars = ", ".join(f"{k} = {v:.4g}" for k, v in f["params"].items())
            self.messages.addItem(f"ƒ {f['label']}: {f['equation']} · {pars} · R² = {f['r2']:.4f} (n = {f['n']})")
        self.tabs.setTabText(0, f"Checks ({len(problems)})" if problems else "Checks")

    # ------------------------------------------------------------ copy / save / export
    def copy_figure(self):
        if self.session.result is None:
            return
        png = self.session.png(600)
        if sys.platform == "win32":     # F-024: EMF + PNG + DIB through the Win32 API (what PowerPoint pastes)
            try:
                from .clipboard_win import copy_figure as win_copy
                got = win_copy(png, 600, tuple(self.session.result.canvas_mm))
                self.messages.addItem(f"copied to clipboard ({', '.join(got)}, "
                                      f"{self.session.result.canvas_mm[0]:.1f} x {self.session.result.canvas_mm[1]:.1f} mm)"
                                      " - paste in PowerPoint with Ctrl+V")
                self.statusBar().showMessage("figure copied - paste in PowerPoint with Ctrl+V", 5000)
                return got
            except Exception as e:  # noqa: BLE001  fall back to Qt below
                self.messages.addItem(f"⚠ Windows clipboard: {e}; using Qt clipboard")
        img = QImage.fromData(png, "PNG")
        dpm = round(600 / 0.0254)          # 600 dpi so PowerPoint can size it physically
        img.setDotsPerMeterX(dpm)
        img.setDotsPerMeterY(dpm)
        md = QMimeData()
        md.setImageData(img)
        md.setData("image/png", QByteArray(png))
        QApplication.clipboard().setMimeData(md)
        self.messages.addItem("copied to clipboard (PNG 600 dpi)")
        return ["Qt image", "image/png"]

    EXPORT_FILTERS = [("PNG image, 600 dpi (*.png)", ("png",)), ("SVG vector (*.svg)", ("svg",)),
                      ("PDF vector (*.pdf)", ("pdf",)), ("SVG + PDF + PNG (*.svg)", ("svg", "pdf", "png"))]

    def save_figure(self):
        """F-025: Save = the figure as one .ncdl file (figure + data + measured file); images go via Export."""
        if self.session.path is None:
            return None
        if getattr(self, "ncdl_path", None):        # opened or saved as one file: Ctrl+S keeps it one file
            return self.save_ncdl(self.ncdl_path)
        return self.save_ncdl_dialog()

    def export_dialog(self):
        """F-025: pick the format in the dialog's file type list; the extension follows it."""
        if self.session.path is None:
            return None
        start = str((self.save_base or self.session.path.with_suffix("")).with_suffix(".png"))
        filters = ";;".join(f for f, _ in self.EXPORT_FILTERS)
        p, chosen = QFileDialog.getSaveFileName(self, "Export figure", start, filters)
        if not p:
            return None
        return self.export_to(p, dict(self.EXPORT_FILTERS).get(chosen))

    def export_to(self, path, formats=None):
        path = Path(path)
        if not formats:                               # typed an extension: that format
            ext = path.suffix.lower().lstrip(".")
            formats = (ext,) if ext in ("png", "svg", "pdf") else ("png",)
        self.save_base = path.with_suffix("")
        try:
            files = self.session.export(path.parent, basename=path.stem, formats=formats)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Cannot export", str(e))
            return None
        images = [f for f in files if f.suffix.lower() in (".png", ".svg", ".pdf")]
        self.messages.addItem("exported: " + ", ".join(f.name for f in images) + f"  ({path.parent})")
        self.statusBar().showMessage("exported " + ", ".join(f.name for f in images), 6000)
        return files

    def open_user_folder(self):
        """~/.ncdlplot with its three sub-folders and a note on what goes where (examples ship with the program)."""
        from ..io import importers
        root = presets.USER_DIR.parent
        for d in (presets.USER_DIR, importers.USER_DIR, importers.FORMATS_DIR):
            d.mkdir(parents=True, exist_ok=True)
        note = root / "README.txt"
        if not note.exists():
            note.write_text(
                "NCDL Plot - your folder (program updates never touch it)\n\n"
                "presets/    figure presets (.json, schema v1). Save them from the window or edit a copy.\n"
                "importers/  your own file readers (.py). Example: examples_importers next to NCDLPlot.exe.\n"
                "formats/    no-code readers (.json): which files, what each column means.\n"
                "            Example: examples_formats next to NCDLPlot.exe.\n"
                "Problems with a file are shown in the window (preset list, Checks tab) instead of stopping it.\n",
                encoding="utf-8")
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))

    def batch_dialog(self):
        """B-018: pick files and a folder; each file is drawn with the current settings."""
        start = str(self.session.path.parent) if self.session.path else ""
        files, _ = QFileDialog.getOpenFileNames(self, "Data files for batch export", start,
                                                "Data (*.csv *.txt *.dat *.tsv *.xls *.xlsx *.xlsm);;All (*)")
        if not files:
            return
        out = QFileDialog.getExistingDirectory(self, "Folder for the figures", str(Path(files[0]).parent))
        if out:
            self.run_batch(files, out)

    def run_batch(self, files, out_dir, formats=("svg", "pdf", "png")):
        from ..batch import batch_export, summary
        recipe = self.session.preset_from_current("current settings") if self.session.path else self.session.preset
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            items = batch_export(files, recipe, out_dir, formats)
        finally:
            QApplication.restoreOverrideCursor()
        text = summary(items)
        self.messages.clear()
        for line in text.splitlines():
            self.messages.addItem(line)
        self.tabs.setCurrentIndex(0)
        self.statusBar().showMessage(f"batch: {text.splitlines()[0]} -> {out_dir}", 8000)
        return items

    # ------------------------------------------------------------ undo / redo / re-open
    def push_undo(self):
        import time
        if self.session.path is None or self._building:
            return
        now = time.monotonic()
        if now - self._last_push > 0.8:        # rapid spin-box steps count as one change
            self.undo_stack.append(self.session.snapshot())
            del self.undo_stack[:-50]
            self.redo_stack.clear()
        self._last_push = now

    def _restore(self, snap):
        self.session.restore(snap)
        self.populate_columns()
        self.sync_widgets()
        self.refresh(structure=True)

    def undo(self):
        if self.undo_stack:
            self.redo_stack.append(self.session.snapshot())
            self._restore(self.undo_stack.pop())
            self._last_push = 0.0

    def redo(self):
        if self.redo_stack:
            self.undo_stack.append(self.session.snapshot())
            self._restore(self.redo_stack.pop())
            self._last_push = 0.0

    def sync_widgets(self):
        """Put the session's settings back into the panels (after undo, redo or re-open)."""
        self._building = True
        s = self.session
        for key in self.axes.w:
            self.axes.set_values(key, s.axis.get(key, {}))
        fp = self.figure_panel
        for wdg in (fp.mode, fp.base, fp.cw, fp.ch, fp.fw, fp.fh, fp.fl, fp.ft, fp.line, fp.major, fp.minor, fp.tdir):
            wdg.blockSignals(True)
        sz = s.size
        fp.mode.setCurrentIndex(fp.mode.findData("page" if sz.mode == "canvas" and sz.margins_mm else "frame"))
        fp.base.setValue(sz.base_pt)
        fp.fw.setValue(sz.frame_mm[0])
        fp.fh.setValue(sz.frame_mm[1])
        if sz.canvas_mm and sz.margins_mm:
            fp.cw.setValue(sz.canvas_mm[0])
            fp.ch.setValue(sz.canvas_mm[1])
            fp.fl.setValue(sz.margins_mm[0])
            fp.ft.setValue(sz.margins_mm[3])
            fp.fw.setValue(sz.canvas_mm[0] - sz.margins_mm[0] - sz.margins_mm[1])
            fp.fh.setValue(sz.canvas_mm[1] - sz.margins_mm[2] - sz.margins_mm[3])
        for spin, k in ((fp.line, "line_width"), (fp.major, "major_len"), (fp.minor, "minor_len")):
            spin.setValue(s.frame[k] if s.frame.get(k) is not None else spin.minimum())
        fp.color.set_color(s.frame.get("color", "#1A1A1A"))
        fp.tdir.setCurrentIndex(max(fp.tdir.findData(s.frame.get("tick_dir", "in")), 0))
        for wdg in (fp.mode, fp.base, fp.cw, fp.ch, fp.fw, fp.fh, fp.fl, fp.ft, fp.line, fp.major, fp.minor, fp.tdir):
            wdg.blockSignals(False)
        fp._sync_enabled()
        self._building = False

    def open_figure_dialog(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open saved figure", "", "Figure (*.ncdl *.png *.json)")
        if p:
            self.load_figure(p)

    def save_ncdl_dialog(self):
        """F-016: one file with the figure, all its data and the measured file."""
        if self.session.path is None:
            return None
        start = str((self.save_base or self.session.path.with_suffix("")).with_suffix(".ncdl"))
        p, _ = QFileDialog.getSaveFileName(self, "Save as one file", start, "NCDL figure (*.ncdl)")
        return self.save_ncdl(p) if p else None

    def save_ncdl(self, path):
        try:
            out = self.session.save_ncdl(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Cannot save", str(e))
            return None
        self.ncdl_path = out
        self.messages.addItem(f"saved: {out.name} (figure + all data + measured file in one file)")
        return out

    def load_figure(self, path):
        try:
            if str(path).lower().endswith((".ncdl", ".png")):
                self.session.open_ncdl(path)
            else:
                self.session.load_figure(path)
        except Exception as e:  # say why; keep the window usable
            QMessageBox.warning(self, "Cannot open figure", f"{Path(path).name}\n\n{e}")
            return
        self.save_base = Path(path).with_suffix("")
        self.ncdl_path = Path(path) if str(path).lower().endswith(".ncdl") else None
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.update_file_label()
        self.populate_columns()
        self.populate_data()
        self.sync_widgets()
        self.refresh(structure=True)

    # ------------------------------------------------------------ presets
    def on_preset(self, preset):
        self.push_undo()
        self.session.apply_preset(preset)
        self.update_file_label()
        if self.session.path is None:
            self.sync_widgets()          # F-029: Figure panel shows the preset's size even before a file
            return
        self.axes.clear()
        self.sync_roles()
        self.refresh(structure=True)
        self.sync_widgets()

    def save_preset(self, name):
        if self.session.path is None:
            QMessageBox.information(self, "Save preset", "Open a data file first; the preset is taken from it.")
            return
        pr = self.session.preset_from_current(name, description=f"saved from {self.session.path.name}")
        presets.save(pr)
        self.session.preset = pr
        self.preset_panel.reload(select=name)
        self.update_file_label()

    def update_file_label(self):
        name = self.session.path.name if self.session.path else "Drop a data file here or press Ctrl+O"
        pr = f"  \u00b7  preset: {self.session.preset.name}" if self.session.preset else ""
        hm = "  \u00b7  matrix shown as a heatmap (set a column role to draw curves instead)" \
            if getattr(self.session, "heatmap", False) else ""
        self.file_label.setText(f"<b>{name}</b>{pr}{hm}")


def apply_light_theme(app) -> None:
    """F-023: Windows dark mode gave dialogs (colour picker) dark backgrounds with dark text. The program uses
    one light look everywhere: Fusion style and a light palette, whatever the system theme."""
    from PySide6.QtGui import QPalette
    try:
        app.styleHints().setColorScheme(Qt.ColorScheme.Light)     # Qt >= 6.8
    except Exception:  # noqa: BLE001
        pass
    app.setStyle("Fusion")
    p = QPalette()
    for role, col in ((QPalette.Window, "#F3F3F3"), (QPalette.WindowText, "#1A1A1A"), (QPalette.Base, "#FFFFFF"),
                      (QPalette.AlternateBase, "#F7F7F7"), (QPalette.Text, "#1A1A1A"), (QPalette.Button, "#F0F0F0"),
                      (QPalette.ButtonText, "#1A1A1A"), (QPalette.ToolTipBase, "#FFFFE1"),
                      (QPalette.ToolTipText, "#1A1A1A"), (QPalette.Highlight, "#2F6FD0"),
                      (QPalette.HighlightedText, "#FFFFFF"), (QPalette.PlaceholderText, "#7A7A7A"),
                      (QPalette.BrightText, "#C00000"), (QPalette.Link, "#1F5FBF")):
        p.setColor(role, QColor(col))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        p.setColor(QPalette.Disabled, role, QColor("#A0A0A0"))
    app.setPalette(p)


def main(argv=None) -> int:
    app = QApplication.instance() or QApplication(sys.argv if argv is None else argv)
    apply_light_theme(app)
    w = MainWindow()
    args = sys.argv[1:] if argv is None else argv[1:]
    if args:
        w.load_file(args[0])
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
