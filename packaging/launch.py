"""Entry point for the Windows build: double-click NCDLPlot.exe -> the window opens."""
import sys

from ncdlplot.gui.main_window import main

if __name__ == "__main__":
    sys.exit(main())
