"""Simulate Maya's hidden startup screen and right splitter, no 3D scene or login."""
import sys
from types import SimpleNamespace
from pathlib import Path
import unittest

from PySide2 import QtCore as C, QtWidgets as W, QtTest
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex.edge import Edge
from maya_codex.panel import Panel


class EdgeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        win = self.win = W.QMainWindow()
        win.setAttribute(C.Qt.WA_DontShowOnScreen, True)
        win.resize(1300, 730)
        split = self.split = W.QSplitter()
        win.setCentralWidget(split)
        split.addWidget(W.QFrame())
        tab = self.tab = W.QTabWidget()
        split.addWidget(tab)
        panel = self.panel = Panel()
        panel.controller = SimpleNamespace(busy=False, approvals={})
        tab.addTab(panel, "Codex AI")
        split.setSizes([960,340])
        self.edge = Edge(win,SimpleNamespace(PANEL=panel))
        self.edge.initial_fold()
        win.show()
        self.app.processEvents()
        self.edge.initial_fold()
        self.app.processEvents()

    def tearDown(self):
        self.edge.dispose()
        self.win.close()
        self.win.deleteLater()
        self.app.processEvents()

    def slide(self, opening):
        edge = self.edge
        edge.click()
        self.assertEqual(edge.target, opening)
        self.assertGreater(edge.overlay.width(),250)
        self.assertEqual(edge.motion.startValue()>edge.motion.endValue(), opening)
        edge.motion.setCurrentTime(edge.motion.duration())
        self.app.processEvents()
        edge.sync()
        self.assertEqual(self.panel.isVisible(), opening)
        self.assertFalse(edge.overlay.isVisible())
        self.assertTrue(edge.isVisible())

    def test_startup_and_draft(self):
        self.assertFalse(self.panel.isVisible())
        self.assertEqual(self.split.sizes()[1],0)
        self.slide(True)
        self.panel.editor.setPlainText("保留草稿")
        self.panel.camera.setChecked(True)
        self.slide(False)
        self.assertEqual(self.split.sizes()[1],0)
        self.win.resize(1100,700)
        self.app.processEvents()
        self.edge.sync()
        self.assertEqual(self.edge.x()+self.edge.width(),self.win.width())
        self.slide(True)
        self.assertEqual(self.panel.editor.toPlainText(),"保留草稿")
        self.assertTrue(self.panel.camera.isChecked())

    def test_reverse(self):
        self.edge.click()
        self.edge.motion.setCurrentTime(60)
        x = self.edge.overlay.x()
        self.edge.click()
        self.assertEqual(x,self.edge.motion.startValue())
        self.edge.motion.setCurrentTime(self.edge.motion.duration())
        self.app.processEvents()
        self.assertFalse(self.panel.isVisible())
        self.assertFalse(self.edge.overlay.isVisible())
        self.slide(True)

    def test_review_kept_while_collapsed(self):
        self.slide(True)
        self.panel.controller.busy = True
        self.panel.controller.approvals = {"a": "pending"}
        self.panel.ask("a","测试","21*2")
        self.slide(False)
        self.assertEqual(self.edge.activity,"等待确认")
        self.slide(True)
        self.assertTrue(self.panel.review.isVisible())
        self.assertEqual(self.panel.script.toPlainText(),"21*2")

    def test_history_kept_while_collapsed(self):
        self.slide(True)
        self.panel.show_history([],None)
        self.panel.history_search.setText("骨骼")
        self.slide(False)
        self.slide(True)
        self.assertTrue(self.panel.history_page.isVisible())
        self.assertEqual(self.panel.history_search.text(),"骨骼")


if __name__ == "__main__":
    unittest.main()
