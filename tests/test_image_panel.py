import ntpath
import unittest
from types import SimpleNamespace
from unittest import mock

from editor import image_panel
from editor.image_panel import ImagePanel


class LoadFromPathTest(unittest.TestCase):
    def test_qt_path_on_windows(self):
        windows_os = SimpleNamespace(
            path=SimpleNamespace(
                normpath=ntpath.normpath,
                dirname=ntpath.dirname,
                join=ntpath.join,
                splitext=ntpath.splitext,
                getctime=lambda _: 0,
            ),
            listdir=lambda _: ["a.jpg", "b.JPG"],
        )
        panel = mock.Mock()
        panel._build_image_list_from_path = lambda p: ImagePanel._build_image_list_from_path(
            panel, p
        )

        with mock.patch.object(image_panel, "os", windows_os):
            ImagePanel.load_from_path(panel, "C:/photos/b.JPG")

        self.assertEqual(panel.image_path, "C:\\photos\\b.JPG")
        self.assertEqual(panel.current_index, 1)
        panel.load_image.assert_called_once()


if __name__ == "__main__":
    unittest.main()
