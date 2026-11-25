"""U-001 UI audit: change every input widget of the main window once (fresh window each time) and report the
ones that do not change the figure spec. Expected 'NO CHANGE': zoom, 'change:' scope, a value that equals the
automatic one (Scale Auto->Linear on a linear axis, Legend auto->on). Anything else is a dead control.

    QT_QPA_PLATFORM=offscreen python tools/ui_audit.py [file]          # panels
    AUDIT_TABLES=1 QT_QPA_PLATFORM=offscreen python tools/ui_audit.py  # widgets inside the Plots table
"""
import sys, hashlib
from PySide6.QtWidgets import (QApplication, QComboBox, QCheckBox, QAbstractSpinBox, QSpinBox, QDoubleSpinBox,
                               QLineEdit, QTableWidget, QPushButton)
from ncdlplot.gui.main_window import MainWindow
app = QApplication(sys.argv)
FILE = sys.argv[1] if len(sys.argv) > 1 else "samples/synthetic/keithley_transfer_like.xls"
def fresh():
    global w
    w = MainWindow(); w.resize(1600, 1000); w.show(); w.load_file(FILE); app.processEvents()
    return w
fresh()

def spec_hash():
    app.processEvents()
    try:
        w.refresh()
    except Exception as e:
        return "ERR " + repr(e)[:80]
    s = w.session.spec
    return hashlib.md5((s.model_dump_json() if s else "none").encode()).hexdigest()

def name(wdg):
    parts = []
    p = wdg
    while p is not None and p is not w:
        t = p.objectName() or (p.title() if hasattr(p, "title") and callable(p.title) and isinstance(p.title(), str) else "")
        if t: parts.append(t)
        p = p.parentWidget()
    tip = wdg.toolTip()[:50].replace("\n", " ")
    return f"{type(wdg).__name__} [{' < '.join(parts[:2])}] tip='{tip}'"

skip_tables = [t for t in w.findChildren(QTableWidget)]
import os
def in_table(wdg):
    if os.environ.get("AUDIT_TABLES"):
        return not any(t.isAncestorOf(wdg) for t in skip_tables)
    return any(t.isAncestorOf(wdg) for t in skip_tables)

results = []
def collect():
  return [x for x in w.findChildren(QComboBox) + w.findChildren(QCheckBox) + w.findChildren(QAbstractSpinBox)
           + w.findChildren(QLineEdit)
           if x.isVisibleTo(w) and x.isEnabled() and not in_table(x)
           and not isinstance(x.parentWidget(), (QAbstractSpinBox, QComboBox))]
n = len(collect())
for i in range(n):
    old_w = w; fresh(); old_w.close(); old_w.deleteLater()
    skip_tables[:] = w.findChildren(QTableWidget)
    wdg = collect()[i]
    before = spec_hash()
    try:
        if isinstance(wdg, QComboBox):
            if wdg.count() < 2: continue
            old = wdg.currentIndex(); wdg.setCurrentIndex((old + 1) % wdg.count()); wdg.activated.emit(wdg.currentIndex())
            label = f"{wdg.itemText(old)!r}->{wdg.currentText()!r}"
        elif isinstance(wdg, QCheckBox):
            wdg.click(); label = f"checked={wdg.isChecked()}"
        elif isinstance(wdg, QAbstractSpinBox):
            v = wdg.value(); nv = v + 3 * wdg.singleStep() if v + 3 * wdg.singleStep() <= wdg.maximum() else v - 3 * wdg.singleStep()
            wdg.setValue(nv); wdg.editingFinished.emit(); label = f"{v}->{wdg.value()}"
        elif isinstance(wdg, QLineEdit):
            wdg.setText("2"); wdg.editingFinished.emit(); label = "text=2"
    except Exception as e:
        results.append(("ERROR", name(wdg), repr(e)[:80])); continue
    after = spec_hash()
    results.append(("ok" if after != before else "NO CHANGE", name(wdg), label))
for r in results:
    if r[0] != "ok":
        print(*r, sep=" | ")
print(len(results), "widgets,", sum(r[0] == "ok" for r in results), "changed the figure")
