"""NCDL Plot main window (PySide6).

Left: file + column panel (what each column is, its role) + axis/size controls.
Right: preview drawn by the same renderer as the exported files, shown at physical size.
Every control edits the Session; a short timer then re-renders, so changes show at once.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QPixmap
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout,
                               QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow,
                               QMessageBox, QPushButton, QScrollArea, QSplitter, QTableWidget, QTableWidgetItem,
                               QToolBar, QVBoxLayout, QWidget)

from .. import __version__
from ..core.spec import Size
from .session import QUANTITY_LABELS, ROLE_LABELS, ROLES, Session

DATA_FILTER = "Data (*.csv *.txt *.tsv *.dat *.xlsx *.xls);;All files (*)"


def _num(text: str):
    text = text.strip().replace("−", "-")
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


class AxisBox(QGroupBox):
    """Title, scale, range and step for one axis. Empty field = automatic."""

    def __init__(self, which: str, on_change):
        super().__init__(f"{which.upper()} axis")
        self.which, self.on_change = which, on_change
        f = QFormLayout(self)
        self.title = QLineEdit()
        self.title.setPlaceholderText("auto  (e.g. V_{DS} (V), I_{D} (\\mu A))")
        self.log = QCheckBox("log")
        self.rev = QCheckBox("reverse")
        self.lo, self.hi, self.step = QLineEdit(), QLineEdit(), QLineEdit()
        for w, ph in ((self.lo, "min"), (self.hi, "max"), (self.step, "step")):
            w.setPlaceholderText(ph)
            w.setMaximumWidth(70)
        row = QHBoxLayout()
        for w in (self.lo, self.hi, self.step):
            row.addWidget(w)
        flags = QHBoxLayout()
        flags.addWidget(self.log)
        flags.addWidget(self.rev)
        flags.addStretch()
        f.addRow("Title", self.title)
        f.addRow("Range", row)
        f.addRow("", flags)
        self.title.editingFinished.connect(self._changed)
        for w in (self.lo, self.hi, self.step):
            w.editingFinished.connect(self._changed)
        self.log_touched = False
        self.log.toggled.connect(self._log_changed)
        self.rev.toggled.connect(self._changed)

    def _log_changed(self):
        self.log_touched = True  # from now on the user's choice wins over the automatic one
        self._changed()

    def _changed(self):
        self.on_change(self)

    def values(self) -> dict:
        lo, hi = _num(self.lo.text()), _num(self.hi.text())
        return {"title": self.title.text().strip() or None,
                "scale": ("log" if self.log.isChecked() else "linear") if self.log_touched else None,
                "range": (lo, hi) if lo is not None and hi is not None and lo != hi else None,
                "major": _num(self.step.text()),
                "reverse": self.rev.isChecked() or None}

    def show_spec(self, axis) -> None:
        """Reflect what the renderer decided (auto values) without firing change signals."""
        for w in (self.log, self.rev):
            w.blockSignals(True)
        self.log.setChecked(axis.scale == "log")
        self.rev.setChecked(axis.reverse)
        for w in (self.log, self.rev):
            w.blockSignals(False)
        if not self.title.text():
            self.title.setPlaceholderText(axis.title or "auto")


class MainWindow(QMainWindow):
    def __init__(self, session: Session | None = None):
        super().__init__()
        self.session = session or Session()
        self.setWindowTitle(f"NCDL Plot {__version__}")
        self.setAcceptDrops(True)
        self.timer = QTimer(self, singleShot=True, interval=120)
        self.timer.timeout.connect(self.refresh)
        self._building_table = False
        self._build_ui()
        self.resize(1280, 820)

    # ------------------------------------------------------------ layout
    def _build_ui(self):
        tb = QToolBar("Main")
        tb.setMovable(False)
        self.addToolBar(tb)
        for text, key, fn in (("Open", QKeySequence.Open, self.open_dialog),
                              ("Export", QKeySequence.Save, self.export_dialog)):
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(fn)
            tb.addAction(a)
        tb.addSeparator()
        self.swap_btn = QPushButton("X ↔ Y")
        self.swap_btn.setToolTip("Swap X and the first Y column")
        self.swap_btn.clicked.connect(self.swap_xy)
        tb.addWidget(self.swap_btn)
        tb.addSeparator()
        tb.addWidget(QLabel(" Plot as "))
        self.kind = QComboBox()
        self.kind.addItems(["Auto", "Line", "Symbols", "Line + symbols"])
        self.kind.currentIndexChanged.connect(self.on_kind)
        tb.addWidget(self.kind)
        tb.addSeparator()
        tb.addWidget(QLabel(" Zoom "))
        self.zoom = QComboBox()
        self.zoom.addItems(["Fit", "100%", "150%", "200%"])
        self.zoom.setToolTip("100% = physical size, as it will appear in PowerPoint at 100%")
        self.zoom.currentIndexChanged.connect(lambda _: self.timer.start())
        tb.addWidget(self.zoom)
        for key, which in (("L", "y"), ("Shift+L", "x")):
            a = QAction(f"log {which}", self)
            a.setShortcut(key)
            a.triggered.connect(lambda _=False, w=which: self.toggle_log(w))
            self.addAction(a)

        left = QWidget()
        lv = QVBoxLayout(left)
        self.file_label = QLabel("Drop a data file here or press Open (Ctrl+O)")
        self.file_label.setWordWrap(True)
        lv.addWidget(self.file_label)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["Column", "Quantity", "Role", "Guess"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        lv.addWidget(self.table, 3)
        self.xbox = AxisBox("x", self.on_axis)
        self.ybox = AxisBox("y", self.on_axis)
        lv.addWidget(self.xbox)
        lv.addWidget(self.ybox)
        size = QGroupBox("Size (frame fixed)")
        sf = QFormLayout(size)
        self.fw, self.fh, self.base = QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox()
        for w, (lo, hi, v, suf) in zip((self.fw, self.fh, self.base),
                                       ((20, 300, Size().frame_mm[0], " mm"), (20, 300, Size().frame_mm[1], " mm"),
                                        (5, 30, Size().base_pt, " pt"))):
            w.setRange(lo, hi)
            w.setValue(v)
            w.setSuffix(suf)
            w.setDecimals(1)
            w.valueChanged.connect(self.on_size)
        row = QHBoxLayout()
        row.addWidget(self.fw)
        row.addWidget(QLabel("×"))
        row.addWidget(self.fh)
        sf.addRow("Frame", row)
        sf.addRow("Base font", self.base)
        lv.addWidget(size)

        right = QWidget()
        rv = QVBoxLayout(right)
        self.preview = QLabel()
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background: white;")
        scroll = QScrollArea()
        scroll.setWidget(self.preview)
        scroll.setWidgetResizable(True)
        self.scroll = scroll
        rv.addWidget(scroll, 5)
        self.info = QLabel()
        rv.addWidget(self.info)
        self.messages = QListWidget()
        self.messages.setMaximumHeight(110)
        rv.addWidget(self.messages)

        split = QSplitter()
        split.addWidget(left)
        split.addWidget(right)
        split.setSizes([430, 850])
        self.setCentralWidget(split)

    # ------------------------------------------------------------ file
    def open_dialog(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open data", "", DATA_FILTER)
        if p:
            self.load_file(p)

    def load_file(self, path):
        try:
            self.session.load(path)
        except Exception as e:  # unreadable file: say why, keep the window usable
            QMessageBox.warning(self, "Cannot read file", f"{Path(path).name}\n\n{e}")
            return
        self.file_label.setText(f"<b>{Path(path).name}</b>")
        for box in (self.xbox, self.ybox):
            for w in (box.title, box.lo, box.hi, box.step):
                w.clear()
            box.log_touched = False
        self.kind.blockSignals(True)
        self.kind.setCurrentIndex(0)
        self.kind.blockSignals(False)
        self.populate_table()
        self.refresh()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            self.load_file(urls[0].toLocalFile())

    # ------------------------------------------------------------ column panel
    def populate_table(self):
        self._building_table = True
        cols = self.session.columns
        self.table.setRowCount(len(cols))
        for i, c in enumerate(cols):
            item = QTableWidgetItem(c.name)
            item.setFlags(item.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 0, item)
            q = QComboBox()
            for key, lab in QUANTITY_LABELS.items():
                q.addItem(lab, key)
            q.setCurrentIndex(q.findData(self.session.quantity(c.name)))
            q.currentIndexChanged.connect(lambda _=0, col=c.name, w=q: self.on_quantity(col, w.currentData()))
            self.table.setCellWidget(i, 1, q)
            r = QComboBox()
            for key in ROLES:
                r.addItem(ROLE_LABELS[key], key)
            r.setCurrentIndex(r.findData(self.session.roles.get(c.name, "none")))
            r.currentIndexChanged.connect(lambda _=0, col=c.name, w=r: self.on_role(col, w.currentData()))
            self.table.setCellWidget(i, 2, r)
            why = "constant" if c.role == "constant" else ("0/1 flag" if c.role == "flag" else
                                                          f"{c.confidence * 100:.0f}%")
            g = QTableWidgetItem(why)
            g.setFlags(g.flags() & ~Qt.ItemIsEditable)
            self.table.setItem(i, 3, g)
        self.table.resizeColumnsToContents()
        self._building_table = False

    def sync_roles(self):
        """After a change that moves other roles (one X only), update the dropdowns."""
        self._building_table = True
        for i, c in enumerate(self.session.columns):
            w = self.table.cellWidget(i, 2)
            w.blockSignals(True)
            w.setCurrentIndex(w.findData(self.session.roles.get(c.name, "none")))
            w.blockSignals(False)
        self._building_table = False

    def on_role(self, col, role):
        if self._building_table:
            return
        self.session.set_role(col, role)
        self.sync_roles()
        self.timer.start()

    def on_quantity(self, col, q):
        if self._building_table:
            return
        self.session.set_quantity(col, q)
        self.timer.start()

    def swap_xy(self):
        self.session.swap_xy()
        self.sync_roles()
        for w_from, w_to in ((self.xbox, self.ybox),):
            for a, b in ((w_from.title, w_to.title), (w_from.lo, w_to.lo), (w_from.hi, w_to.hi),
                         (w_from.step, w_to.step)):
                ta, tb_ = a.text(), b.text()
                a.setText(tb_)
                b.setText(ta)
        self.timer.start()

    # ------------------------------------------------------------ quick bar / axes / size
    def on_axis(self, box: AxisBox):
        self.session.set_axis(box.which, **box.values())
        self.timer.start()

    def toggle_log(self, which):
        box = self.xbox if which == "x" else self.ybox
        box.log.setChecked(not box.log.isChecked())

    def on_kind(self, i):
        self.session.kind = [None, "line", "scatter", "line+symbol"][i]
        self.timer.start()

    def on_size(self, *_):
        self.session.size = self.session.size.model_copy(
            update={"frame_mm": (self.fw.value(), self.fh.value()), "base_pt": self.base.value()})
        self.timer.start()

    # ------------------------------------------------------------ render
    def preview_dpi(self) -> float:
        scr = self.screen() or QApplication.primaryScreen()
        return (scr.logicalDotsPerInch() if scr else 96.0) * self.devicePixelRatioF()

    def refresh(self):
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
                          f"{res.canvas_mm[0]:.1f} × {res.canvas_mm[1]:.1f} mm · base "
                          f"{self.session.size.base_pt:g} pt · zoom {zoom_txt}")
        self.xbox.show_spec(self.session.spec.x)
        self.ybox.show_spec(self.session.spec.y)
        for w in res.warnings:
            if "Arial" not in w:
                self.messages.addItem(f"⚠ {w}")
        for o in res.overlaps:
            self.messages.addItem(f"overlap: {o}")

    def export_dialog(self):
        if self.session.path is None:
            return
        start = str(self.session.path.with_suffix(""))
        p, _ = QFileDialog.getSaveFileName(self, "Export (svg + pdf + png + json)", start, "Figure base name (*)")
        if p:
            p = Path(p)
            files = self.session.export(p.parent, basename=p.stem)
            self.messages.addItem("saved: " + ", ".join(f.name for f in files))


def main(argv=None) -> int:
    app = QApplication.instance() or QApplication(sys.argv if argv is None else argv)
    w = MainWindow()
    args = sys.argv[1:] if argv is None else argv[1:]
    if args:
        w.load_file(args[0])
    w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
