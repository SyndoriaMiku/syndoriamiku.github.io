"""Smoke test for the Qt shell: it builds and both pages switch.

Skips when PySide6 is not installed. CI runs it with QT_QPA_PLATFORM=offscreen
and STV_NER_PRELOAD=0 so no model is loaded.

Run from the repository root:

    python -m unittest discover -s tests
"""
import os
import sys
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["STV_NER_PRELOAD"] = "0"

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from PySide6.QtWidgets import QApplication
    import studio
    _QT_ERROR = None
except Exception as error:  # pragma: no cover - depends on the host
    QApplication = None
    studio = None
    _QT_ERROR = error


@unittest.skipIf(studio is None, f"PySide6/studio unavailable: {_QT_ERROR}")
class StudioSmokeTest(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            cls.app = QApplication.instance() or QApplication([])
        except Exception as error:  # pragma: no cover - depends on the host
            raise unittest.SkipTest(f"Qt platform unavailable: {error}")

    def test_builds_and_switches_both_pages(self):
        window = studio.StoryStudio()
        self.app.processEvents()
        self.assertEqual(window.stack.currentIndex(), 0)
        window.show_page(1)
        self.app.processEvents()
        self.assertEqual(window.stack.currentIndex(), 1)
        window.show_page(0)
        self.app.processEvents()
        self.assertEqual(window.stack.currentIndex(), 0)
        window.deleteLater()
        self.app.processEvents()


if __name__ == "__main__":
    unittest.main()
