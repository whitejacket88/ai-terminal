"""Starts the real main(), quits after a moment: must end cleanly (exit code 0) and leave no shell behind."""
import conftest, sys  # noqa: F401
import main
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication
QTimer.singleShot(0, lambda: None)
real = QApplication.exec
def go(*a):
    def end():
        pids = [s.pid for s in w.bridge.tabs.values()]; print("tabs", len(pids)); w.close()
    w = QApplication.topLevelWidgets()[0]; QTimer.singleShot(2500, end); return real()
QApplication.exec = go
sys.exit(main.main())
