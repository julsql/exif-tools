"""Rapport d'erreur : popup à chaque exception non gérée, envoi au dev sur demande.

Les crashs natifs (segfault Qt, torch…) tuent le process : faulthandler les écrit dans un
fichier, proposé à l'envoi au lancement suivant.
"""
from __future__ import annotations

import faulthandler
import os
import platform
import re
import sys
import threading
import traceback

import requests
from PyQt6.QtCore import QObject, Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
)

REPORT_URL = "https://grafana.julsql.fr/crash-report"
CRASH_LOG = os.path.join(os.path.expanduser("~"), ".exiftools", "crash.log")
MAX_TRACE = 3000


def anonymize(text: str) -> str:
    """Retire le nom d'utilisateur des chemins."""
    text = text.replace(os.path.expanduser("~"), "~")
    return re.sub(r"([/\\](?:Users|home)[/\\])[^/\\\"'\n]+", r"\1<user>", text)


def _report(version: str, error: str, location: str, trace: str) -> dict:
    return {
        "app": "exiftools",
        "version": version,
        "os": f"{platform.system()} {platform.release()} {platform.machine()}",
        "error": anonymize(error)[:200],
        "location": anonymize(location)[:200],
        "trace": anonymize(trace)[-MAX_TRACE:],
    }


def build_report(version: str, exc_type, exc, tb) -> dict:
    frames = traceback.extract_tb(tb)
    location = ""
    if frames:
        last = frames[-1]
        location = f"{os.path.basename(last.filename)}:{last.lineno} ({last.name})"
    error = f"{exc_type.__name__}: {exc}"
    return _report(version, error, location, "".join(traceback.format_exception(exc_type, exc, tb)))


def build_native_report(version: str, dump: str) -> dict:
    first_line = dump.strip().splitlines()[0]
    return _report(version, first_line, "crash natif", dump)


def send_report(report: dict) -> bool:
    try:
        requests.post(REPORT_URL, json=report, timeout=5).raise_for_status()
        return True
    except requests.RequestException as e:
        print(f"Erreur lors de l'envoi du rapport : {e}")
        return False


class CrashDialog(QDialog):
    def __init__(self, report: dict, parent=None):
        super().__init__(parent)
        self.report = report
        self.setWindowTitle("Rapport d'erreur")
        self.setModal(True)
        self.resize(640, 400)

        layout = QVBoxLayout(self)

        self.message = QLabel(
            "ExifTools a rencontré une erreur :\n"
            f"{report['error']}\n\n"
            "Seules les informations ci-dessous seront envoyées au développeur."
        )
        self.message.setTextFormat(Qt.TextFormat.PlainText)
        self.message.setWordWrap(True)
        layout.addWidget(self.message)

        details = QPlainTextEdit(
            f"ExifTools {report['version']} — {report['os']}\n\n{report['trace']}"
        )
        details.setReadOnly(True)
        layout.addWidget(details)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        close_btn = QPushButton("Fermer")
        close_btn.clicked.connect(self.reject)
        buttons.addWidget(close_btn)
        self.send_btn = QPushButton("Envoyer au dev")
        self.send_btn.setDefault(True)
        self.send_btn.clicked.connect(self.send)
        buttons.addWidget(self.send_btn)
        layout.addLayout(buttons)

    def send(self) -> None:
        if send_report(self.report):
            self.message.setText("Rapport envoyé, merci !")
            self.send_btn.setEnabled(False)
        else:
            self.message.setText("L'envoi a échoué. Vérifiez votre connexion puis réessayez.")


class CrashReporter(QObject):
    # Signal : les exceptions de threads doivent ouvrir la popup dans le thread Qt
    crashed = pyqtSignal(dict)

    def __init__(self, version: str):
        super().__init__()
        self.version = version
        self._seen: set[tuple[str, str]] = set()
        self._open = False
        self._log = None
        self.crashed.connect(self.show_report)

    def install(self) -> None:
        sys.excepthook = self.handle
        threading.excepthook = lambda a: self.handle(a.exc_type, a.exc_value, a.exc_traceback)

    def handle(self, exc_type, exc, tb) -> None:
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
            return
        if sys.stderr:  # absent dans les builds fenêtrés
            traceback.print_exception(exc_type, exc, tb)
        self.crashed.emit(build_report(self.version, exc_type, exc, tb))

    def show_report(self, report: dict) -> None:
        # Une erreur répétée (timer, repaint) ne doit pas empiler les popups
        key = (report["error"], report["location"])
        if self._open or key in self._seen:
            return
        self._seen.add(key)
        self._open = True
        try:
            CrashDialog(report).exec()
        finally:
            self._open = False

    def watch_native_crashes(self, path: str = CRASH_LOG) -> None:
        """Propose le crash du lancement précédent, puis surveille le lancement courant."""
        dump = ""
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if os.path.exists(path):
                with open(path, encoding="utf-8", errors="replace") as f:
                    dump = f.read()
            self._log = open(path, "w", encoding="utf-8")
            faulthandler.enable(file=self._log)
        except OSError as e:
            print(f"Journal de crash indisponible : {e}")
        if dump.strip():
            self.show_report(build_native_report(self.version, dump))
