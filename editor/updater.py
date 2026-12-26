"""Mise à jour depuis les releases GitHub : télécharge, vérifie, remplace l'app et la relance."""
from __future__ import annotations

import hashlib
import importlib.util
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass

import requests
from packaging import version
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QApplication, QMessageBox, QProgressDialog

GITHUB_REPO = "julsql/exif-tools"
LATEST_URL = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
RELEASE_PAGE = f"https://github.com/{GITHUB_REPO}/releases/latest"
TITLE = "Mise à jour"


class UpdateError(Exception):
    pass


class UpdateCancelled(Exception):
    pass


@dataclass
class Release:
    version: str
    notes: str
    assets: list[dict]


def fetch_latest() -> Release:
    response = requests.get(LATEST_URL, timeout=5)
    response.raise_for_status()
    data = response.json()
    notes = re.sub(r" \([0-9a-f]{40}( & [0-9a-f]{40})*\)", "", data.get("body") or "")
    notes = re.sub(r"<img\b[^>]*/?>", "", notes, flags=re.IGNORECASE)
    return Release(data["tag_name"].lstrip("v"), notes, data.get("assets", []))


def is_newer(latest: str, current: str) -> bool:
    return version.parse(latest) > version.parse(current)


def current_edition() -> str:
    return "full" if importlib.util.find_spec("torch") else "lite"


def asset_suffix(system: str, machine: str) -> str | None:
    arm = machine.lower() in ("arm64", "aarch64")
    if system == "Windows":
        return "windows-x86_64-setup.exe"
    if system == "Darwin":
        return "mac-arm.dmg" if arm else "mac-intel.dmg"
    if system == "Linux":
        return f"linux-{'arm64' if arm else 'x86_64'}.tar.gz"
    return None


def pick_asset(release: Release, system: str, machine: str, edition: str) -> dict | None:
    name = f"ExifTools-{release.version}-{edition}-{asset_suffix(system, machine)}"
    return next((a for a in release.assets if a["name"] == name), None)


def install_target() -> str | None:
    """Ce qui sera remplacé ; None si l'app ne peut pas se mettre à jour elle-même."""
    if not getattr(sys, "frozen", False):
        return None
    folder = os.path.dirname(sys.executable)
    system = platform.system()
    if system == "Windows":
        # Installée par Inno Setup, qui demande lui-même les droits administrateur
        return folder if os.path.exists(os.path.join(folder, "unins000.exe")) else None
    if system == "Darwin":
        target = os.path.dirname(os.path.dirname(folder))
        valid = target.endswith(".app")
    else:
        target = folder
        # Garde-fou : ne remplacer qu'un dossier PyInstaller, jamais le home de l'utilisateur
        valid = os.path.isdir(os.path.join(folder, "_internal"))
    if valid and os.access(os.path.dirname(target), os.W_OK) and os.access(target, os.W_OK):
        return target
    return None


def download(asset: dict, path: str, progress) -> None:
    """Télécharge l'asset et vérifie son SHA-256 ; progress(reçu, total) renvoie False pour annuler."""
    algorithm, _, expected = (asset.get("digest") or "").partition(":")
    if algorithm != "sha256" or not expected:
        raise UpdateError("GitHub ne fournit pas d'empreinte pour ce fichier.")
    sha = hashlib.sha256()
    received = 0
    with requests.get(asset["browser_download_url"], stream=True, timeout=30) as response:
        response.raise_for_status()
        with open(path, "wb") as f:
            for chunk in response.iter_content(1 << 20):
                f.write(chunk)
                sha.update(chunk)
                received += len(chunk)
                if not progress(received, asset["size"]):
                    raise UpdateCancelled()
    if sha.hexdigest() != expected:
        raise UpdateError("La mise à jour est corrompue ou incomplète.")


def swap(new: str, target: str) -> None:
    """Remplace target par new ; l'ancienne version reste en .old jusqu'au prochain lancement."""
    old = target + ".old"
    shutil.rmtree(old, ignore_errors=True)
    os.rename(target, old)
    try:
        os.rename(new, target)
    except OSError:
        os.rename(old, target)
        raise


def cleanup_old() -> None:
    target = install_target()
    if target and platform.system() != "Windows":
        shutil.rmtree(target + ".old", ignore_errors=True)


def install_linux(archive: str, target: str) -> None:
    # Extraction à côté de la cible : le renommage doit rester sur le même disque
    with tempfile.TemporaryDirectory(dir=os.path.dirname(target)) as work:
        with tarfile.open(archive) as tar:
            tar.extractall(work, filter="data")
        new = os.path.join(work, "ExifTools")
        if not os.path.isfile(os.path.join(new, "ExifTools")):
            raise UpdateError("Archive illisible.")
        swap(new, target)


def install_mac(dmg: str, target: str) -> None:
    with tempfile.TemporaryDirectory(dir=os.path.dirname(target)) as work:
        mount = os.path.join(work, "mount")
        new = os.path.join(work, "ExifTools.app")
        subprocess.run(
            ["hdiutil", "attach", "-nobrowse", "-readonly", "-mountpoint", mount, dmg],
            check=True,
            capture_output=True,
        )
        try:
            subprocess.run(["ditto", os.path.join(mount, "ExifTools.app"), new], check=True)
        finally:
            subprocess.run(["hdiutil", "detach", mount, "-force"], capture_output=True)
        swap(new, target)


def clean_env() -> dict:
    """Environnement d'une nouvelle instance, sans les variables du bundle PyInstaller en cours."""
    env = dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")
    original = env.pop("LD_LIBRARY_PATH_ORIG", None)
    if original is not None:
        env["LD_LIBRARY_PATH"] = original
    elif getattr(sys, "frozen", False):
        env.pop("LD_LIBRARY_PATH", None)
    return env


def apply_update(path: str, target: str) -> None:
    """Installe le fichier téléchargé et lance la nouvelle version ; l'app doit ensuite quitter."""
    system = platform.system()
    if system == "Windows":
        # L'installeur relance l'app (section [Run] du script Inno Setup)
        os.startfile(path, arguments="/SILENT /SUPPRESSMSGBOXES /NORESTART /CLOSEAPPLICATIONS")
    elif system == "Darwin":
        install_mac(path, target)
        subprocess.Popen(["open", "-n", target], env=clean_env())
    else:
        install_linux(path, target)
        subprocess.Popen(
            [os.path.join(target, "ExifTools")], env=clean_env(), start_new_session=True
        )


def _offer_page(parent, text: str) -> None:
    box = QMessageBox(QMessageBox.Icon.Information, TITLE, text, parent=parent)
    box.setTextFormat(Qt.TextFormat.RichText)
    box.setText(
        text.replace("\n", "<br>") + f'<br><br><a href="{RELEASE_PAGE}">{RELEASE_PAGE}</a>'
    )
    box.exec()


def _download_and_apply(window, asset: dict, target: str) -> None:
    dialog = QProgressDialog("Téléchargement de la mise à jour…", "Annuler", 0, 100, window)
    dialog.setWindowTitle(TITLE)
    dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
    dialog.setMinimumDuration(0)
    dialog.setAutoReset(False)

    def progress(received: int, total: int) -> bool:
        dialog.setValue(min(99, received * 100 // total))
        QApplication.processEvents()
        return not dialog.wasCanceled()

    # Sous Windows, l'installeur s'exécute après la fermeture : le dossier doit lui survivre
    work = tempfile.mkdtemp(prefix="exiftools-maj-")
    path = os.path.join(work, asset["name"])
    try:
        download(asset, path, progress)
        dialog.setLabelText("Installation…")
        dialog.setCancelButton(None)
        QApplication.processEvents()
        # Enregistre les métadonnées en cours avant de remplacer l'app
        window.image_panel.autosave_requested.emit()
        apply_update(path, target)
    except UpdateCancelled:
        return
    except (
        OSError,
        UpdateError,
        requests.RequestException,
        subprocess.SubprocessError,
        tarfile.TarError,
    ) as e:
        dialog.close()
        _offer_page(window, f"La mise à jour a échoué : {e}")
        return
    finally:
        dialog.close()
        if platform.system() != "Windows":
            shutil.rmtree(work, ignore_errors=True)
    window.close()
    QApplication.quit()


def check_for_update(window, current: str, silent: bool) -> None:
    """silent : au démarrage, ne rien afficher s'il n'y a pas de nouvelle version."""
    try:
        release = fetch_latest()
    except (requests.RequestException, KeyError, ValueError) as e:
        print(f"Erreur lors de la vérification de mise à jour : {e}")
        if not silent:
            _offer_page(window, "Impossible de vérifier les mises à jour.")
        return

    if not is_newer(release.version, current):
        if not silent:
            QMessageBox.information(window, TITLE, f"Vous avez la dernière version ({current}).")
        return

    message = f"La version {release.version} est disponible.\n\n{release.notes}"
    target = install_target()
    asset = pick_asset(release, platform.system(), platform.machine(), current_edition())
    if not target or not asset:
        _offer_page(window, message)
        return

    box = QMessageBox(QMessageBox.Icon.Information, TITLE, message, parent=window)
    box.setTextFormat(Qt.TextFormat.PlainText)
    install = box.addButton("Mettre à jour", QMessageBox.ButtonRole.AcceptRole)
    box.addButton("Plus tard", QMessageBox.ButtonRole.RejectRole)
    box.exec()
    if box.clickedButton() is install:
        _download_and_apply(window, asset, target)
