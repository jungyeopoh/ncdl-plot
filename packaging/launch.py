"""Entry point for the Windows build: double-click NCDLPlot.exe -> the window opens.

`NCDLPlot.exe --selftest <data file> <out.png>` (used by the build workflow) opens the window off screen, loads
the file, renders the figure and writes the PNG, so a build that misses a library fails before anyone gets it.
"""
import sys


def selftest(data: str, out: str) -> int:
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    from ncdlplot.gui.main_window import MainWindow
    app = QApplication.instance() or QApplication(sys.argv[:1])
    w = MainWindow()
    w.load_file(data)
    png = w.session.png()
    with open(out, "wb") as f:
        f.write(png)
    w.close()
    app.processEvents()
    return 0 if png[:4] == b"\x89PNG" else 1


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--selftest":
        sys.exit(selftest(sys.argv[2], sys.argv[3]))
    from ncdlplot.gui.main_window import main
    sys.exit(main())
