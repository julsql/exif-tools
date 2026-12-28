# Exif tools

Desktop application to view and edit the EXIF metadata of a photo, with a map for GPS coordinates and
optional AI species recognition. Python and PyQt6; the user interface is in French.

[Latest release](https://github.com/julsql/exif-tools/releases/latest)

<p align="center">
  <img src="docs/screenshots/editor.jpg" alt="Photo, metadata and map" width="90%">
</p>

<sub>Demonstration metadata. Photo: Uoaei1, [CC BY-SA 4.0](https://commons.wikimedia.org/wiki/File:Papilio_machaon_Mitterbach_01.jpg).</sub>

## Features

- View photos (JPG, PNG, GIF) and their metadata, browse to the next or previous one
- Edit the creation date and geographic coordinates, directly or from a map
- Species recognition with a link to iNaturalist (full edition)
- Light and dark themes

## Getting started

### Prerequisites

Python 3 with `pip` (release builds use Python 3.15).

### Installation

Installers are attached to the [latest release](https://github.com/julsql/exif-tools/releases/latest)
(`.dmg`, `-setup.exe`, `.tar.gz`), in two editions: **lite** (no AI) and **full** (not available on
Windows or Intel Macs).

On Linux: `./scripts/install-86_64.sh` (x86_64, `EDITION=full` for the full edition) or
`./scripts/install-all.sh` (Debian/Ubuntu, from source, uses `sudo apt`); `./scripts/uninstall.sh`
removes it. `install-arm64.sh` and `install-mac.sh` are out of date.

From source:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt       # full edition
pip install -r requirements-lite.txt  # or lite edition
```

### Run

```bash
python3 main.py
```

## Configuration

Settings and the recognition model (downloaded from Hugging Face) are stored in `~/.exiftools/`. The
app checks GitHub for updates at launch; a crash report is only sent if you click "Envoyer au dev".

## Tests

```bash
python3 -m unittest discover -s tests
```

## Deployment

Write the number in `version.txt` (no trailing newline), run `python3 bump_version.py`, push a tag
`X.Y.Z` (no `v`) and publish a GitHub release: CI builds and attaches the installers.

To build locally: `pip install pyinstaller`, then `pyinstaller --noconfirm --clean ExifTools.spec`
(prefix `EXIFTOOLS_EDITION=lite` for lite); output in `dist/`.

More: [docs/development.md](docs/development.md).
