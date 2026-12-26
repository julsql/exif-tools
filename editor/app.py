# python
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from editor import resource_path, updater
from editor.crash_report import CrashReporter
from editor.main_window import MainWindow

VERSION = "2.1.3"


def main_qt() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName("ExifTools")

    icon_path = resource_path("assets/icon.png")
    app.setWindowIcon(QIcon(icon_path))

    reporter = CrashReporter(VERSION)
    reporter.install()

    win = MainWindow(app, VERSION)
    win.show()

    reporter.watch_native_crashes()

    updater.cleanup_old()
    updater.check_for_update(win, VERSION, silent=True)

    raise SystemExit(app.exec())
