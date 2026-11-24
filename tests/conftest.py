"""Shared pytest hooks.

On Windows CI the offscreen Qt platform can crash while the interpreter tears
down QApplication *after* all tests have passed, which turns a green run into
exit code 1. When NCDL_HARD_EXIT=1 is set we close every widget, then leave the
process with pytest's own exit status before that teardown happens.
"""
import os
import sys

_STATUS = {"code": 0}


def pytest_sessionfinish(session, exitstatus):
    _STATUS["code"] = int(exitstatus)


def pytest_unconfigure(config):
    if os.environ.get("NCDL_HARD_EXIT") != "1":
        return
    try:
        from PySide6.QtWidgets import QApplication

        app = QApplication.instance()
        if app is not None:
            for w in app.topLevelWidgets():
                w.close()
            app.processEvents()
    except Exception:
        pass
    sys.stdout.flush()
    sys.stderr.flush()
    if sys.platform == "win32":
        # os._exit still runs the DLL detach code, where Qt's offscreen plugin can crash (access violation
        # after every test passed, CI run 45339249429); TerminateProcess ends the process without it
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.TerminateProcess(k32.GetCurrentProcess(), _STATUS["code"])
    os._exit(_STATUS["code"])
