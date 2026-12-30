"""Test routing, preference and allowed Maya operations without touching a real scene."""
from pathlib import Path
from unittest.mock import patch, MagicMock
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from maya_codex import routine,controller,panel
from PySide2 import QtWidgets as W


class RoutineTest(unittest.TestCase):
    def test_model(self):
        maya=MagicMock()
        maya.polyCube.return_value=["box","history"]
        plan=routine.prepare("""import maya.cmds as cmds
box = cmds.polyCube(name='box', height=2)[0]
cmds.move(0, 1, 0, box, absolute=True)
cmds.setAttr(box + '.rotateY', 35)
print(box)""")
        self.assertTrue(plan.writes)
        self.assertEqual(plan.run(maya),'box')
        maya.move.assert_called_once_with(0,1,0,'box',absolute=True)
        maya.setAttr.assert_called_once_with('box.rotateY',35)
        self.assertEqual(maya.undoInfo.call_count,2)

    def test_read(self):
        maya=MagicMock()
        maya.ls.return_value=["ball"]
        plan=routine.prepare("sel=cmds.ls(sl=True) or []\nprint(len(sel),sel[0])")
        self.assertFalse(plan.writes)
        self.assertEqual(plan.run(maya),'1 ball')
        maya.undoInfo.assert_not_called()
        self.assertFalse(routine.prepare("cmds.xform('x',q=True,ws=True,t=True)").writes)

    def test_review_first(self):
        for code in ["cmds.delete('box')","cmds.file(new=True,force=True)",
                     "cmds.file(save=True)", "cmds.loadPlugin('p')","cmds.evalDeferred('foo')",
                     "cmds.setAttr('n.fileTextureName','x',type='string')",
                     "cmds.setAttr('n.before',2)", "cmds.scriptNode(name='foo')",
                     "cmds.polyCube(sx=50000)", "cmds.xform('x',**opts)",
                     "cmds.currentTime(17)", "cmds.move(0,1,2)", "mel.eval('a')",
                     "import os", "getattr(cmds, 'file')()", "cmds.ls.__call__()",
                     "cmds.playbackOptions(q=False,minTime=1)", "a=open('x')",
                     "for i in range(10): cmds.polyCube()", "cmds.polySphere(name=__import__('sys'))"]:
            with self.subTest(code=code):
                self.assertIsNone(routine.prepare("cmds.polyCube()\n"+code))

    def test_undo_on_error(self):
        maya=MagicMock()
        maya.move.side_effect=RuntimeError("failed")
        with self.assertRaises(RuntimeError):
            routine.prepare("cmds.move(1,2,3,'p')").run(maya)
        maya.undoInfo.assert_called_with(closeChunk=True)


class PanelRoutingTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        for obj in (patch.object(routine,"PREF",Path(d.name)/"pref.json"),
                    patch.object(controller.Controller,"connect_server",lambda _:None),
                    patch.object(controller.scene,"stamp",return_value=(1,)),
                    patch.object(routine,"undo_enabled",return_value=True)):
            obj.start()
            self.addCleanup(obj.stop)
        routine.persist("routine")
        self.ui=panel.Panel()
        self.c=controller.Controller(self.ui,history=controller.History(Path(d.name)/"history"))
        self.c.conn=MagicMock()
        self.c.thread="t"
        self.c.turn="u"
        self.c.busy=True
        self.c.auto_this_turn=True
        self.c.auto_stamp=(1,)
        self.req={"id":7,"method":"item/tool/call","params":{"threadId":"t","turnId":"u",
                  "tool":"maya_python","arguments":{"summary":"test","code":"cmds.polyCube(name='demo')"}}}

    def tearDown(self):
        self.c.close()
        self.ui.deleteLater()
        self.app.processEvents()

    def test_migration(self):
        for raw, expected in (('{"enabled":true}', "routine"), ('{"enabled":false}', "ask"),
                              ('{"enabled":true,"mode":"invalid"}', "ask"), ("[]", "ask"),
                              ("broken", "ask")):
            routine.PREF.write_text(raw)
            self.assertEqual(routine.permission(), expected)

    def test_confirm_full_and_downgrade(self):
        with patch.object(self.ui,"_confirm_full",return_value=(False,True)):
            self.ui.choose_permission("full")
        self.assertEqual(self.ui.mode, "routine")
        with patch.object(self.ui,"_confirm_full",return_value=(True,False)):
            self.ui.choose_permission("full")
        self.assertEqual(self.ui.mode, "full")
        self.assertEqual(routine.permission(), "routine")
        self.ui.choose_permission("ask")
        with patch.object(self.ui,"_confirm_full",return_value=(True,True)):
            self.ui.choose_permission("full")
        self.assertEqual(routine.permission(), "full")
        self.ui.choose_permission("routine")
        self.assertEqual(routine.permission(), "routine")

    @patch.object(controller.scene, "execute", return_value="ok")
    def test_full_and_stale(self, execute):
        self.c.end()
        self.c.signed = True
        with patch.object(self.ui, "_confirm_full", return_value=(True,False)):
            self.ui.choose_permission("full")
        self.c.submit("demo")
        self.c.turn="u"
        self.req["params"]["arguments"]["code"]="print(42)"
        self.c.server_request(self.req)
        execute.assert_called_once_with("print(42)")
        self.assertFalse(self.c.approvals)
        self.assertTrue(self.c.conn.send.call_args.args[0]["result"]["success"])
        self.req["params"]["turnId"]="old"
        self.c.server_request(self.req)
        self.assertEqual(execute.call_count,1)
        self.assertFalse(self.c.conn.send.call_args.args[0]["result"]["success"])

    @patch.object(controller.scene, "execute", side_effect=RuntimeError("test"))
    def test_full_failure_does_not_retry(self, execute):
        self.c.full_this_turn=True
        self.ui.mode="full"
        self.c.server_request(self.req)
        execute.assert_called_once()
        self.assertFalse(self.c.approvals)
        self.assertFalse(self.c.conn.send.call_args.args[0]["result"]["success"])

    @patch.object(controller.scene, "execute")
    def test_no_mid_turn_upgrade(self, execute):
        self.ui.set_busy(True)
        self.req["params"]["arguments"]["code"]="print(42)"
        self.c.server_request(self.req)
        with patch.object(self.ui, "_confirm_full", return_value=(True,True)) as confirm:
            self.ui.choose_permission("full")
            confirm.assert_not_called()
        execute.assert_not_called()
        self.assertTrue(self.c.approvals)
        self.assertEqual(self.ui.mode, "routine")

    @patch.object(routine,"run",return_value="ok")
    def test_automatic(self,run):
        self.c.server_request(self.req)
        run.assert_called_once()
        self.assertFalse(self.c.approvals)
        self.assertTrue(self.c.conn.send.call_args.args[0]["result"]["success"])

    @patch.object(routine,"run")
    def test_manual_persists(self,run):
        self.ui.choose_permission("ask")
        self.assertEqual(routine.permission(), "ask")
        self.c.server_request(self.req)
        run.assert_not_called()
        self.assertTrue(self.c.approvals)

    @patch.object(routine,"run")
    def test_scene_changed(self,run):
        self.c.auto_stamp=(2,)
        self.c.server_request(self.req)
        run.assert_not_called()
        self.assertTrue(self.c.approvals)

    @patch.object(routine,"run")
    def test_dangerous_mix(self,run):
        self.req["params"]["arguments"]["code"]+="\ncmds.delete('x')"
        self.c.server_request(self.req)
        run.assert_not_called()
        self.assertTrue(self.c.approvals)

    @patch.object(routine,"run")
    def test_no_undo(self,run):
        routine.undo_enabled.return_value=False
        self.c.server_request(self.req)
        run.assert_not_called()
        self.assertTrue(self.c.approvals)


if __name__=="__main__":
    unittest.main()
