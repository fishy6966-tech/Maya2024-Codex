"""Hidden PySide2 checks. Execute in a separate mayapy process, never in the scene."""
from pathlib import Path
import sys
import unittest

try:
    from PySide2 import QtCore as C, QtGui as G, QtWidgets as W, QtTest
except ImportError as exc:
    raise unittest.SkipTest("Use mayapy for panel tests") from exc
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex.panel import Panel
from maya_codex import sidebar
from unittest.mock import patch
import tempfile
import json

Qt = C.Qt


class TestPanel(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.pref = Path(directory.name)/"sidebar.json"
        path = patch.object(sidebar,"PREF",self.pref)
        path.start()
        self.addCleanup(path.stop)
        self.panel = Panel()
        self.panel.setAttribute(Qt.WA_DontShowOnScreen, True)
        self.panel.resize(310, 570)
        self.panel.show()
        self.app.processEvents()

    def tearDown(self):
        self.panel.close()
        self.panel.deleteLater()
        self.app.processEvents()

    def test_composer(self):
        ui = self.panel
        events = []
        ui.submitted.connect(lambda *args: events.append(args))
        ui.stopped.connect(lambda: events.append('stop'))
        ui.camera.setChecked(True)
        ui.editor.setPlainText('测试')
        ui.editor.moveCursor(G.QTextCursor.End)
        QtTest.QTest.keyClick(ui.editor, Qt.Key_Return, Qt.ShiftModifier)
        self.assertEqual(ui.editor.toPlainText(), '测试\n')
        ui.editor.insertPlainText('下一行')
        QtTest.QTest.keyClick(ui.editor, Qt.Key_Return)
        self.assertEqual(events, [('测试\n下一行', True)])
        self.assertEqual(ui.editor.toPlainText(), '')
        self.assertFalse(ui.camera.isChecked())
        ui.set_busy(True)
        ui.editor.setPlainText('草稿')
        QtTest.QTest.keyClick(ui.editor, Qt.Key_Return)
        self.assertTrue(ui.reconnect.isEnabled())
        self.assertFalse(ui.account.isEnabled())
        ui.send.click()
        self.assertEqual(events, [('测试\n下一行', True), 'stop'])
        ui.finish()
        self.assertEqual(ui.editor.toPlainText(), '草稿')

    def test_preedit(self):
        ui = self.panel
        events = []
        ui.submitted.connect(lambda *args: events.append(args))
        ui.editor.setPlainText('好')
        self.app.sendEvent(ui.editor, G.QInputMethodEvent('pin', []))
        QtTest.QTest.keyClick(ui.editor, Qt.Key_Return)
        self.assertEqual(events, [])

    def test_approval_queue(self):
        ui = self.panel
        choices = []
        ui.decision.connect(lambda *args: choices.append(args))
        ui.set_busy(True)
        script = 'x="<img src=file:///a>"\n' * 1024
        ui.ask('A', 'Python', script)
        ui.ask('B', 'Python', 'test')
        ui.note('waiting')
        self.assertIs(ui.pages.currentWidget(), ui.review)
        self.assertEqual(ui.script.toPlainText(), script)
        ui.review.findChild(W.QPushButton, 'accept').click()
        self.assertEqual(ui.script.toPlainText(), 'test')
        ui.review.findChild(W.QPushButton, 'deny').click()
        self.assertEqual(choices, [('A', True), ('B', False)])
        ui.ask('C', 'Python', 'test')
        ui.finish()
        self.assertIs(ui.pages.currentWidget(), ui.chat)
        self.assertEqual(ui.script.toPlainText(), '')
        self.assertEqual(len(choices), 2)

    def test_literal_chat(self):
        ui = self.panel
        ui.append_user('问题')
        ui.append_delta('一')
        ui.append_delta('二')
        ui.append_delta('<img src=file:///a>')
        ui.finish()
        self.assertIn('一二<img src=file:///a>', ui.chat.toPlainText())
        ui.clear_chat()
        self.assertIs(ui.pages.currentWidget(), ui.intro)
        self.assertEqual(ui.chat.toPlainText(), '')

    def test_model_states(self):
        ui = self.panel
        values = []
        ui.modelChanged.connect(values.append)
        ui.set_models(['A', 'B', 'B'], 'A')
        self.assertTrue(ui.models.isEnabled())
        self.assertEqual(ui.models.count(), 2)
        self.assertEqual(values, [])
        ui.models.activated[int].emit(1)
        self.assertEqual(values, ['B'])
        ui.set_busy(True)
        self.assertFalse(ui.models.isEnabled())

    def test_history_lookup_and_back(self):
        ui = self.panel
        ui.append_user("原来的对话")
        ui.editor.setPlainText("未发送的草稿")
        ui.camera.setChecked(True)
        data = [dict(id=str(i), title="测试 %d " % i + "文" * 90,
                     updated="2026-12-29 22:05", count=i+1, model="GPT-%s" % i)
                for i in range(16)]
        ui.historyRequested.connect(lambda: ui.show_history(data, "0"))
        chosen = []
        ui.chatSelected.connect(chosen.append)
        ui.history_btn.click()
        self.app.processEvents()
        self.assertIs(ui.pages.currentWidget(), ui.chat)
        self.assertTrue(ui.entry.isVisible())
        self.assertTrue(ui.history_page.isVisible())
        self.assertLess(ui.history_page.geometry().right(), ui.body.geometry().left())
        self.assertEqual(ui.pages.indexOf(ui.history_page), -1)
        self.assertGreater(ui.history_scroll.verticalScrollBar().maximum(), 0)
        ui.history_search.setText("gpt-4")
        self.assertEqual([i for i, (_, row) in enumerate(ui._history_items) if not row.isHidden()], [4])
        ui.history_search.setText("测试 2")
        row = ui._history_items[2][1]
        row.findChild(W.QPushButton, "openChat").click()
        self.assertEqual(chosen, ["2"])
        ui.history_search.setText("无匹配标题")
        self.assertTrue(ui.history_empty.isVisible())
        ui.history_back.click()
        self.assertIs(ui.pages.currentWidget(), ui.chat)
        self.assertFalse(ui.history_btn.isChecked())
        self.assertEqual(ui.editor.toPlainText(), "未发送的草稿")
        self.assertTrue(ui.camera.isChecked())
        ui.history_btn.click()
        self.assertFalse(ui.history_search.text())
        ui._history_items[0][1].findChild(W.QPushButton, "openChat").click()
        self.assertEqual(chosen, ["2"])
        self.assertTrue(ui.entry.isVisible())
        ui.set_busy(True)
        self.assertFalse(ui.history_btn.isEnabled())

    def test_drag_and_dock_resize(self):
        ui = self.panel
        ui.resize(805,570)
        ui.show_history([])
        self.app.processEvents()
        self.assertEqual(ui.history_page.width(),232)
        handle = ui.splitter.handle(1)
        pos = handle.rect().center()
        target = pos+C.QPoint(90,0)
        QtTest.QTest.mousePress(handle,Qt.LeftButton,Qt.NoModifier,pos)
        self.app.sendEvent(handle, G.QMouseEvent(C.QEvent.MouseMove, target, handle.mapToGlobal(target),
                                                Qt.NoButton,Qt.LeftButton,Qt.NoModifier))
        QtTest.QTest.mouseRelease(handle,Qt.LeftButton,Qt.NoModifier,handle.rect().center())
        self.app.processEvents()
        self.assertEqual(ui.history_page.width(),322)
        saved = {"width":322,"expanded":True}
        self.assertEqual(json.loads(self.pref.read_text()),saved)
        ui.resize(530,570)
        self.app.processEvents()
        self.assertLess(ui.history_page.width(),322)
        self.assertGreaterEqual(ui.body.width(),292)
        self.assertEqual(json.loads(self.pref.read_text()),saved)
        ui.resize(820,570)
        self.app.processEvents()
        self.assertEqual(ui.history_page.width(),322)
        ui.history_back.click()
        self.assertEqual(json.loads(self.pref.read_text()),dict(saved,expanded=False))
        ui.show_history([])
        self.app.processEvents()
        self.assertEqual(ui.history_page.width(),322)
        self.assertEqual(json.loads(self.pref.read_text()),saved)

    def test_sidebar_invalid_pref(self):
        for text in ('bad', '[]', '{"width": -5, "expanded":"no"}'):
            self.pref.write_text(text)
            p = Panel()
            self.assertEqual(p.splitter.preferred_width,232)
            self.assertTrue(p.splitter.expanded)
            p.deleteLater()

    def test_sidebar(self):
        ui = self.panel
        ui.resize(630,550)
        self.app.processEvents()
        ui.editor.setPlainText("草稿")
        items = [dict(id="1",title="test",updated="今天",count=1,body="一条查询Result"),
                 dict(id="2",title="old",updated="昨天",count=2,archived=True)]
        ui.show_history(items)
        self.app.processEvents()
        self.assertTrue(ui._sidebar)
        self.assertTrue(ui.entry.isVisible() and ui.history_page.isVisible())
        ui.history_search.setText("result")
        self.assertEqual(ui.history_count.text(), "1 个对话")
        self.assertIn("查询", ui._history_buttons["1"].detail)
        ui._history_escape()
        ui.archived.click()
        self.assertTrue(ui._history_buttons["2"].isVisible())
        self.assertFalse(ui._history_buttons["1"].isVisible())
        ui.resize(310,550)
        self.app.processEvents()
        self.assertTrue(ui.entry.isVisible())
        self.assertTrue(ui.history_page.isVisible())
        self.assertGreaterEqual(ui.body.width(),292)
        self.assertLess(ui.history_page.geometry().right(), ui.body.geometry().left())
        ui.close_history()
        ui.resize(310,550)
        self.app.processEvents()
        self.assertEqual(ui.width(),310)
        self.assertTrue(ui.history_page.isHidden())
        self.assertEqual(ui.editor.toPlainText(),"草稿")
        self.assertTrue(ui.entry.isVisible())

    def test_more_menu_and_rename(self):
        ui = self.panel
        changes = []
        ui.chatEdited.connect(lambda *args: changes.append(args))
        item = dict(id="1", title="A", updated="今天", count=2)
        ui.show_history([item])
        menu = ui._row_menu(item)
        self.assertEqual([a.data() for a in menu.actions() if not a.isSeparator()],
                         ["pinned", "title", "archived", "delete"])
        ui._history_action(item,"title")
        ui.rename_input.setText("Name")
        ui.rename_input.returnPressed.emit()
        ui._history_action(item,"pinned")
        ui._history_action(item,"archived")
        self.assertEqual(changes, [("1","title","Name"),("1","pinned",True),("1","archived",True)])

    def test_delete_and_clear_history(self):
        ui = self.panel
        deleted = []
        ui.chatDeleted.connect(deleted.append)
        ui.show_history([dict(id="1", title="<img src=file:///a>", updated="今天", count=1)], None)
        def delete_action():
            ui._history_action(dict(id="1", title="<img src=file:///a>"), "delete")
        delete_action()
        self.assertTrue(ui.delete_confirm.isVisible())
        self.assertEqual(ui.delete_title.textFormat(), Qt.PlainText)
        ui.delete_confirm.findChild(W.QPushButton, "deny").click()
        self.assertFalse(ui.delete_confirm.isVisible())
        self.assertEqual(deleted, [])
        delete_action()
        ui.delete_confirm.findChild(W.QPushButton, "confirmDelete").click()
        self.assertEqual(deleted, ["1"])
        ui.show_history([], None)
        self.assertTrue(ui.history_empty.isVisible())
        ui.clear_chat()
        self.assertTrue(ui.entry.isVisible())
        self.assertIs(ui.pages.currentWidget(), ui.intro)
        ui.notify("本地文件错误")
        self.assertTrue(ui.notice.isVisible())


if __name__ == '__main__':
    unittest.main()
