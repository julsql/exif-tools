import os
import sys
import tempfile
import unittest
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import requests
from PyQt6.QtWidgets import QApplication

from editor import crash_report

app = QApplication.instance() or QApplication([])


def raised(message="boom"):
    try:
        raise ValueError(message)
    except ValueError:
        return sys.exc_info()


class CrashReportTest(unittest.TestCase):
    def test_report_is_anonymized(self):
        report = crash_report.build_report("1.0", *raised("/Users/alice/photo.jpg"))
        self.assertEqual(report["error"], "ValueError: /Users/<user>/photo.jpg")
        self.assertIn("test_crash_report.py:", report["location"])
        self.assertNotIn("alice/", report["error"])

    def test_native_report(self):
        report = crash_report.build_native_report("1.0", "Fatal Python error: Segfault\n\nstack")
        self.assertEqual(report["error"], "Fatal Python error: Segfault")

    def test_send_report(self):
        with mock.patch.object(crash_report.requests, "post") as post:
            self.assertTrue(crash_report.send_report({"a": "b"}))
        post.assert_called_once_with(crash_report.REPORT_URL, json={"a": "b"}, timeout=5)
        with mock.patch.object(crash_report.requests, "post", side_effect=requests.Timeout):
            self.assertFalse(crash_report.send_report({}))

    def test_same_error_shown_once(self):
        reporter = crash_report.CrashReporter("1.0")
        info = raised()
        with mock.patch.object(crash_report, "CrashDialog") as dialog:
            with mock.patch.object(sys, "stderr", None):
                reporter.handle(*info)
                reporter.handle(*info)
        dialog.assert_called_once()

    def test_previous_native_crash_is_offered(self):
        reporter = crash_report.CrashReporter("1.0")
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "crash.log")
            with open(path, "w") as f:
                f.write("Fatal Python error: Aborted\n")
            with mock.patch.object(reporter, "show_report") as show:
                with mock.patch.object(crash_report.faulthandler, "enable"):
                    reporter.watch_native_crashes(path)
            show.assert_called_once()
            self.assertEqual(os.path.getsize(path), 0)
            reporter._log.close()


if __name__ == "__main__":
    unittest.main()
