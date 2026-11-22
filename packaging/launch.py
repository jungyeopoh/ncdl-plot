"""Entry point for the Windows build: double-click NCDLPlot.exe -> the window opens.

`NCDLPlot.exe --selftest <data file> <out.png>` (used by the build workflow) creates the window without showing
it, loads the file, renders the figure and writes the PNG, so a build that misses a library fails before anyone
gets it. Dialogs the program would show are written to `<out.png>.log` instead of waiting for a click, and so is
any error, so the workflow can report what went wrong.
"""
import os
import sys
import traceback


def selftest(data: str, out: str) -> int:
    log = open(out + ".log", "w", encoding="utf-8")
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        def no_dialog(*args, **_kw):
            log.write("dialog: " + " | ".join(str(a) for a in args[1:]) + "\n")
            log.flush()
            return QMessageBox.StandardButton.Ok

        for name in ("warning", "critical", "information", "question"):
            setattr(QMessageBox, name, staticmethod(no_dialog))
        from ncdlplot.gui.main_window import MainWindow, apply_light_theme
        app = QApplication.instance() or QApplication(sys.argv[:1])
        apply_light_theme(app)
        w = MainWindow()
        w.load_file(data)
        png = w.session.png()
        with open(out, "wb") as f:
            f.write(png)
        log.write(f"ok: {len(png)} bytes, {len(w.session.spec.series)} series\n")
        if sys.platform == "win32":          # F-024: what PowerPoint will find on the clipboard
            got = w.copy_figure()
            from ncdlplot.gui.clipboard_win import formats_on_clipboard
            log.write(f"clipboard written: {got}; on clipboard: {formats_on_clipboard()}\n")
        files = w.export_to(os.path.join(os.path.dirname(os.path.abspath(out)), "selftest_export.svg"), ("svg", "png"))
        log.write(f"export: {[os.path.basename(str(f)) for f in files or []]}\n")
        nc = w.save_ncdl(os.path.join(os.path.dirname(os.path.abspath(out)), "selftest.ncdl"))
        log.write(f"save .ncdl: {os.path.basename(str(nc)) if nc else None}\n")
        w.close()
        app.processEvents()
        return 0 if png[:4] == b"\x89PNG" else 1
    except BaseException:
        log.write(traceback.format_exc())
        return 2
    finally:
        log.close()


def _quiet_streams():
    """A windowed exe has no console: keep stray prints and warnings out of the way (log file instead)."""
    if sys.stderr is None or sys.stdout is None:
        import os
        folder = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "NCDLPlot")
        os.makedirs(folder, exist_ok=True)
        f = open(os.path.join(folder, "ncdlplot.log"), "a", encoding="utf-8", buffering=1)
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f


if __name__ == "__main__":
    _quiet_streams()
    if len(sys.argv) >= 4 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2], sys.argv[3]))
    from ncdlplot.gui.main_window import main
    sys.exit(main())
