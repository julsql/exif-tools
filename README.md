# Exif tools

Version : 2.1.3

Desktop application to view and edit the EXIF metadata of a photo, with a map for GPS coordinates
and optional AI-powered species recognition. The user interface is in French.

## Features

- Open and view a photo (JPG, JPEG, PNG, GIF) and browse to the next or previous one
- View its metadata: name, format, size, dimensions, capture and modification dates, GPS coordinates
- Edit the metadata: creation date and geographic coordinates
- Show the coordinates on a map (online only) and change them from the map
- Recognise the species in a photo (full edition), with a link to its iNaturalist page
- Light and dark themes

## Preview

<p align="center">
  <img src="docs/screenshots/editor.jpg" alt="Photo, metadata and map" width="90%">
</p>

<sub>Demonstration metadata. Photo: Uoaei1, [CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Papilio_machaon_Mitterbach_01.jpg).</sub>

## Stack

Python, PyQt6 (with Qt WebEngine and Leaflet for the map), Pillow and piexif; birder and PyTorch for
species recognition; PyInstaller for packaging.

## Download

Installers are attached to the [latest release](https://github.com/julsql/exif-tools/releases/latest):
`.dmg` for macOS, `-setup.exe` for Windows and `.tar.gz` for Linux. There are two editions:

- **lite**: no AI, much smaller
- **full**: with species recognition (not available on Windows or Intel Macs)

## Run from source

Prerequisites: Python 3 with `pip` (the release builds use Python 3.15).

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt       # full edition (AI species recognition)
pip install -r requirements-lite.txt  # or lite edition (no AI, lightweight)
python3 main.py
```

AI support is detected at launch: without `torch` and `birder`, species recognition is hidden.

## Configuration and data

The application stores its files in `~/.exiftools/`: settings, and in the full edition the
recognition model (`models/`), downloaded from Hugging Face.

At launch it checks GitHub for a newer release. If it crashes, a popup offers to send a report
(version, OS, stack trace without the user name) to the developer. Nothing is sent unless you click
"Envoyer au dev" (send to developer).

## Tests

```shell
python3 -m unittest discover -s tests
```

## Build

With the dependencies installed, on the target system (or a VM of it):

```bash
pip install pyinstaller
pyinstaller --noconfirm --clean ExifTools.spec                          # full
EXIFTOOLS_EDITION=lite pyinstaller --noconfirm --clean ExifTools.spec   # lite
```

The result is written to `dist/`. Windows builds are always lite.

## Linux install scripts

The scripts are in `scripts/`.

x86_64, from the release archive (lite by default):

```bash
chmod +x ./scripts/install-86_64.sh
./scripts/install-86_64.sh               # or: EDITION=full ./scripts/install-86_64.sh
```

Debian/Ubuntu, other architectures, built from source (uses `sudo apt`):

```bash
chmod +x ./scripts/install-all.sh
./scripts/install-all.sh
```

`scripts/install-arm64.sh` and `scripts/install-mac.sh` are out of date (old release asset name and
old Python version respectively): use the release downloads or `install-all.sh` instead.

Uninstall:

```bash
chmod +x ./scripts/uninstall.sh
./scripts/uninstall.sh
```

## Release

1. Write the new number in `version.txt` (no trailing newline).
2. Run `python3 bump_version.py` to propagate it (README, application and install scripts).
3. Commit, push a tag `X.Y.Z` (no `v` prefix) and publish a GitHub release.

Publishing the release triggers `.github/workflows/release-build.yml`, which builds the installers
and attaches them to it.
