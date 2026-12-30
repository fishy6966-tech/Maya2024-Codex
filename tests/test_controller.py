"""Offline regression tests, no login, project, or active Maya scene required."""
from pathlib import Path
import sys
import unittest
import tempfile
from unittest.mock import patch

from PySide2 import QtWidgets, QtCore
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex import controller, panel, reasoning, sidebar


class Fake(QtCore.QObject):
    received = QtCore.Signal(object)
    failed = QtCore.Signal(str)

    def start(self):
        self.sent = []

    def send(self, obj):
        self.sent.append(obj)

    def close(self):
        pass


class ControllerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def setUp(self):
        fake = patch.object(controller, "Transport", Fake)
        fake.start()
        self.addCleanup(fake.stop)
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        layout = patch.object(sidebar, "PREF", Path(self.directory.name)/"sidebar.json")
        layout.start()
        self.addCleanup(layout.stop)
        with patch.object(controller.routine, "permission",return_value="routine"):
            self.ui = panel.Panel()
        pref = patch.object(reasoning, "PREF", Path(self.directory.name)/"effort.json")
        pref.start()
        self.addCleanup(pref.stop)
        self.c = controller.Controller(self.ui, history=controller.History(self.directory.name+"/history"))
        self.fake = self.c.conn
        self.response({"userAgent":"test"})
        self.response({"account":{"type":"chatgpt"}})
        self.response({"data":[dict(model="fake", isDefault=True)]})
        self.ui.editor.setPlainText("test")
        self.ui.send.click()
        self.assertEqual(self.fake.sent[-1]["params"]["isolatedDynamicTools"], True)
        self.response({"thread":{"id":"a"}})
        self.response({"turn":{"id":"b"}})

    def tearDown(self):
        self.c.close()
        self.ui.deleteLater()
        self.app.processEvents()

    def response(self, data):
        self.fake.received.emit({"id":self.fake.sent[-1]["id"],"result":data})
        self.app.processEvents()

    def ask(self, turn="b"):
        self.fake.received.emit({"id":101,"method":"item/tool/call","params":{
            "turnId":turn,"threadId":"a","tool":"maya_python",
            "arguments":{"summary":"test","code":"21 * 2"}}})
        self.app.processEvents()

    @patch.object(controller.scene, "execute")
    @patch.object(controller.scene, "stamp", return_value=(1,))
    def test_allow_once(self, stamp, execute):
        execute.return_value = "42"
        self.ask()
        execute.assert_not_called()
        self.ui._decide(True)
        self.c.review("101", True)
        execute.assert_called_once_with("21 * 2")
        self.assertTrue(self.fake.sent[-1]["result"]["success"])

    @patch.object(controller.scene, "execute")
    @patch.object(controller.scene, "stamp", side_effect=[(1,),(2,)])
    def test_changed_scene(self, stamp, execute):
        self.ask()
        self.ui._decide(True)
        execute.assert_not_called()
        self.assertFalse(self.fake.sent[-1]["result"]["success"])

    @patch.object(controller.scene, "execute")
    @patch.object(controller.scene, "stamp", return_value=(1,))
    def test_reject(self, stamp, execute):
        self.ask()
        self.ui._decide(False)
        self.assertFalse(self.fake.sent[-1]["result"]["success"])
        self.ask("old")
        self.assertFalse(self.c.approvals)
        execute.assert_not_called()

    def push(self, method, **params):
        self.fake.received.emit({"method":method, "params":dict(threadId="a", turnId="b", **params)})
        self.app.processEvents()

    def test_history_and_reopen(self):
        self.push("item/agentMessage/delta", itemId="msg", delta="hello")
        self.push("item/agentMessage/delta", itemId="msg", delta=" world")
        self.push("item/completed", item={"type":"agentMessage","id":"msg","text":"hello world"})
        self.push("turn/completed", turn={"id":"b","status":"completed"})
        key = self.c.chat_id
        self.assertEqual(self.c.history.load(key)["messages"][-1]["text"],"hello world")
        self.ui.editor.setPlainText("draft")
        self.ui.new_btn.click()
        self.assertTrue(self.ui.history_visible())
        self.assertEqual(len(self.ui._history_items),1)
        self.ui.chatSelected.emit(key)
        self.assertIn("hello world", self.ui.chat.toPlainText())
        self.assertEqual(self.ui.editor.toPlainText(), "draft")
        self.assertIsNone(self.c.thread)
        self.ui.send.click()
        self.response({"thread":{"id":"new"}})
        payload=self.fake.sent[-1]["params"]["input"]
        self.assertIn("hello world", payload[0]["text"])
        self.assertEqual(payload[-1]["text"],"draft")
        self.assertEqual(self.c.chat_id,key)
        self.assertEqual(len(self.c.history.list()),1)

    def levels(self):
        self.push("turn/completed", turn={"id":"b","status":"completed"})
        levels = ["low","medium","high","xhigh","max","ultra","persistent"]
        options = [dict(reasoningEffort=e,description=e) for e in levels]
        self.c.model_list({"data":[
            dict(model="fake",isDefault=True,defaultReasoningEffort="low",supportedReasoningEfforts=options),
            dict(model="smaller",defaultReasoningEffort="medium",supportedReasoningEfforts=options[:3]),
            dict(model="old")]})
        return levels

    def test_efforts_all_in_existing_thread(self):
        levels = self.levels()
        menu = self.ui._effort_menu()
        self.assertEqual([x.data() for x in menu.actions()],levels)
        self.assertEqual([x.text() for x in menu.actions()], ["低","中","高","超高","最大","极致","持续"])
        self.assertEqual(self.ui.effort_btn.toolTip(), "推理等级")
        self.assertEqual(self.c.effort, "low")
        for e in levels[::-1]:
            self.ui.effortChanged.emit(e)
            self.c.submit("offline")
            rpc=self.fake.sent[-1]
            self.assertEqual(rpc["method"], "turn/start")
            self.assertEqual(rpc["params"]["effort"], e)
            self.assertFalse(self.ui.effort_btn.isEnabled())
            self.ui.effortChanged.emit("ultra" if e=="high" else "high")
            self.assertEqual(self.c.effort,e)
            self.response({"turn":{"id":"b"}})
            self.push("turn/completed", turn={"id":"b","status":"completed"})
            self.assertTrue(self.ui.effort_btn.isEnabled())

    def test_new_thread_freezes_settings(self):
        self.levels()
        self.ui.effortChanged.emit("high")
        self.ui.new_btn.click()
        self.c.submit("offline")
        self.assertEqual(self.fake.sent[-1]["method"],"thread/start")
        self.c.model_list({"data":[dict(model="other",isDefault=True)]})
        self.response({"thread":{"id":"other_thread"}})
        turn=self.fake.sent[-1]["params"]
        self.assertEqual((turn["model"],turn["effort"]),("fake","high"))

    def test_effort_persistence_and_unsupported(self):
        self.levels()
        self.ui.effortChanged.emit("persistent")
        self.ui.modelChanged.emit("smaller")
        self.assertEqual(self.c.effort, "medium")
        self.assertEqual(len(self.ui.effort_options),3)
        self.ui.effortChanged.emit("xhigh")
        self.assertEqual(self.c.effort, "medium")
        self.ui.effortChanged.emit("high")
        self.assertEqual(reasoning.load(),{"fake":"persistent","smaller":"high"})
        self.ui.modelChanged.emit("fake")
        self.assertEqual(self.c.effort,"persistent")
        self.ui.modelChanged.emit("old")
        self.assertTrue(self.ui.effort_btn.isHidden())
        self.c.submit("offline")
        self.assertNotIn("effort",self.fake.sent[-1]["params"])

    def test_effort_restore_on_open(self):
        self.levels()
        self.ui.effortChanged.emit("high")
        key=self.c.chat_id
        self.ui.new_btn.click()
        self.ui.modelChanged.emit("smaller")
        self.c.open_chat(key)
        self.assertEqual((self.c.model,self.c.effort), ("fake","high"))
        self.assertEqual(self.ui.effort_btn.text(),"高")
        self.c.model_specs["fake"]["supportedReasoningEfforts"]=[dict(reasoningEffort="low")]
        self.c.sync_effort()
        self.assertEqual(self.c.effort,"low")

    def test_effort_bad_file(self):
        reasoning.PREF.write_text("bad")
        self.assertEqual(reasoning.load(),{})
        self.levels()
        with patch.object(reasoning,"save",side_effect=OSError()):
            self.ui.effortChanged.emit("high")
        self.assertEqual(self.c.effort,"high")
        self.assertIn("无法保存",self.ui.notice.text())

    def test_restart_preserves_collapsed_and_expanded_width(self):
        self.push("turn/completed",turn={"id":"b","status":"completed"})
        self.ui.resize(845,600)
        self.ui.setAttribute(QtCore.Qt.WA_DontShowOnScreen,True)
        self.ui.show()
        self.app.processEvents()
        self.ui.splitter.moveSplitter(320,1)
        self.ui.history_back.click()
        def reopen():
            ui = panel.Panel()
            ui.setAttribute(QtCore.Qt.WA_DontShowOnScreen,True)
            ui.resize(835,600)
            ui.controller = controller.Controller(ui,history=self.c.history)
            ui.show()
            self.app.processEvents()
            self.addCleanup(ui.deleteLater)
            self.addCleanup(ui.controller.close)
            return ui
        folded = reopen()
        self.assertFalse(folded.history_visible())
        self.assertFalse(folded.history_page.isVisible())
        folded.history_btn.click()
        self.app.processEvents()
        self.assertEqual(folded.history_page.width(),320)
        expanded = reopen()
        self.assertTrue(expanded.history_visible())
        self.assertEqual(expanded.history_page.width(),320)
        self.assertEqual(len(expanded._history_items),1)

    def test_sidebar_stays_open(self):
        self.assertTrue(self.ui.history_visible())
        self.push("turn/completed", turn={"id":"b","status":"completed"})
        key = self.c.chat_id
        self.assertEqual(self.ui._history_current,key)
        self.ui.sidebar_new.click()
        self.assertIsNone(self.c.chat_id)
        self.assertTrue(self.ui.history_visible())
        self.ui._history_buttons[key].click()
        self.assertEqual(self.c.chat_id,key)
        self.assertTrue(self.ui.history_visible())
        self.assertIs(self.ui.pages.currentWidget(),self.ui.chat)
        self.ui.history_back.click()
        self.assertFalse(self.ui.history_visible())
        self.ui.new_btn.click()
        self.assertFalse(self.ui.history_visible())
        self.ui.history_btn.click()
        self.assertTrue(self.ui.history_visible())

    def test_manage_and_resume(self):
        self.push("turn/completed", turn={"id":"b","status":"completed"})
        key = self.c.chat_id
        self.assertTrue(self.ui.history_visible())
        self.ui.chatEdited.emit(key, "title", "练习")
        self.ui.chatEdited.emit(key, "pinned", True)
        self.assertIn("已置顶",self.ui._sections)
        self.ui.chatEdited.emit(key, "archived", True)
        self.assertEqual(self.ui.history_count.text(),"0 个对话")
        self.ui.archived.click()
        self.assertEqual(self.ui.history_count.text(),"1 个对话")
        self.ui.chatEdited.emit(key, "archived", False)
        self.ui.recent.click()
        self.ui._open_first()
        self.assertEqual(self.c.thread, "a")
        self.assertEqual(self.c.history.load(key)["title"], "练习")

    def test_delete_no_resurrection(self):
        self.push("turn/completed", turn={"id":"b","status":"completed"})
        self.assertTrue(self.ui.history_visible())
        self.ui.chatDeleted.emit(self.c.chat_id)
        self.assertIsNone(self.c.thread)
        self.assertEqual(self.c.messages,[])
        self.c.save_chat()
        self.assertEqual(self.c.history.list(),[])

    def test_reconnect(self):
        self.c.refresh()
        self.fake.received.emit({"id":self.c.next_id,"error":{"message":"old error"}})
        self.app.processEvents()
        self.assertIsNotNone(self.c.conn)
        self.assertFalse(self.c.busy)
        self.assertIsNone(self.c.thread)

    def test_stop(self):
        self.c.stop()
        self.assertEqual(self.fake.sent[-1]["method"],"turn/interrupt")
        self.fake.received.emit({"method":"turn/completed","params":{
            "threadId":"a","turn":{"id":"b","status":"interrupted"}}})
        self.app.processEvents()
        self.assertFalse(self.c.busy)


if __name__ == "__main__":
    unittest.main()
