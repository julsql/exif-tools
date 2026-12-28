# Development notes

## AI support

It is detected at launch: without `torch` and `birder`, species recognition is hidden. The model is
downloaded from Hugging Face into `~/.exiftools/models/`. Windows builds are always lite.

## Crash reports

At launch it checks GitHub for a newer release. If it crashes, a popup offers to send a report
(version, OS, stack trace without the user name) to the developer. Nothing is sent unless you click
"Envoyer au dev" (send to developer).

## Old install scripts

`scripts/install-arm64.sh` downloads a release asset under an old name, and `scripts/install-mac.sh`
installs an old Python version: use the release downloads or `scripts/install-all.sh` instead.

## Release

`bump_version.py` propagates `version.txt` to the application and the install scripts.
