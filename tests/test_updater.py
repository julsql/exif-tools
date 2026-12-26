import hashlib
import os
import tarfile
import tempfile
import unittest
from unittest import mock

from editor import updater

NAMES = [
    "ExifTools-2.0.0-lite-windows-x86_64-setup.exe",
    "ExifTools-2.0.0-lite-mac-arm.dmg",
    "ExifTools-2.0.0-full-mac-arm.dmg",
    "ExifTools-2.0.0-lite-linux-arm64.tar.gz",
    "ExifTools-2.0.0-full-linux-x86_64.tar.gz",
]
RELEASE = updater.Release("2.0.0", "", [{"name": n} for n in NAMES])


def write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def read(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


class PickAssetTest(unittest.TestCase):
    def test_matches_platform_and_edition(self):
        cases = [
            (("Windows", "AMD64", "lite"), NAMES[0]),
            (("Darwin", "arm64", "lite"), NAMES[1]),
            (("Darwin", "arm64", "full"), NAMES[2]),
            (("Linux", "aarch64", "lite"), NAMES[3]),
            (("Linux", "x86_64", "full"), NAMES[4]),
        ]
        for args, name in cases:
            self.assertEqual(updater.pick_asset(RELEASE, *args)["name"], name)
        self.assertIsNone(updater.pick_asset(RELEASE, "Darwin", "x86_64", "lite"))


class DownloadTest(unittest.TestCase):
    def run_download(self, digest: str, progress=lambda *_: True) -> None:
        response = mock.MagicMock()
        response.__enter__.return_value.iter_content.return_value = [b"ab", b"c"]
        asset = {"browser_download_url": "u", "size": 3, "digest": digest}
        with tempfile.TemporaryDirectory() as tmp:
            with mock.patch.object(updater.requests, "get", return_value=response):
                updater.download(asset, os.path.join(tmp, "f"), progress)

    def test_checks_digest(self):
        self.run_download("sha256:" + hashlib.sha256(b"abc").hexdigest())
        for digest in ("sha256:" + "0" * 64, ""):
            with self.assertRaises(updater.UpdateError):
                self.run_download(digest)

    def test_cancel(self):
        with self.assertRaises(updater.UpdateCancelled):
            self.run_download("sha256:00", progress=lambda *_: False)


class InstallLinuxTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = tmp.name
        self.target = os.path.join(self.root, "app", "ExifTools")
        write(os.path.join(self.target, "ExifTools"), "old")

    def archive(self, member: str) -> str:
        source = os.path.join(self.root, "source", member)
        write(source, "new")
        path = os.path.join(self.root, "update.tar.gz")
        with tarfile.open(path, "w:gz") as tar:
            tar.add(source, arcname=member)
        return path

    def test_replaces_app_folder(self):
        updater.install_linux(self.archive("ExifTools/ExifTools"), self.target)

        self.assertEqual(read(os.path.join(self.target, "ExifTools")), "new")
        self.assertEqual(read(os.path.join(self.target + ".old", "ExifTools")), "old")

    def test_keeps_app_when_archive_is_wrong(self):
        with self.assertRaises(updater.UpdateError):
            updater.install_linux(self.archive("other"), self.target)

        self.assertEqual(read(os.path.join(self.target, "ExifTools")), "old")


class InstallTargetTest(unittest.TestCase):
    def test_none_from_sources(self):
        self.assertIsNone(updater.install_target())

    def test_linux_requires_pyinstaller_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "ExifTools")
            os.makedirs(folder)
            with (
                mock.patch.object(updater.sys, "frozen", True, create=True),
                mock.patch.object(updater.sys, "executable", os.path.join(folder, "ExifTools")),
                mock.patch.object(updater.platform, "system", return_value="Linux"),
            ):
                self.assertIsNone(updater.install_target())
                os.makedirs(os.path.join(folder, "_internal"))
                self.assertEqual(updater.install_target(), folder)


if __name__ == "__main__":
    unittest.main()
