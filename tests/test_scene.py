"""Offline regression checks for the main-thread scene executor, with no Maya file open."""
import sys
from pathlib import Path
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex import scene


class TestApprovedCode(unittest.TestCase):
    def setUp(self):
        maya = MagicMock()
        self.undo = maya.cmds.undoInfo
        self.undo.return_value = True
        mods = {"maya":maya, "maya.cmds":maya.cmds, "maya.api":maya.api,
                "maya.api.OpenMaya":maya.api.OpenMaya, "maya.mel":maya.mel}
        m = patch.dict(sys.modules,mods)
        m.start()
        self.addCleanup(m.stop)

    def test_output_and_undo(self):
        self.assertEqual(scene.execute("x=2\nprint('中文')\nx+5"), "中文\n7")
        self.undo.assert_any_call(openChunk=True, chunkName="Maya Codex")
        self.undo.assert_called_with(closeChunk=True)

    def test_exception_closes_chunk_and_restores_stdout(self):
        original = sys.stdout
        with self.assertRaisesRegex(RuntimeError, "ZeroDivisionError"):
            scene.execute("1/0")
        self.assertIs(sys.stdout, original)
        self.undo.assert_called_with(closeChunk=True)

    def test_invalid_code_does_not_start_chunk(self):
        with self.assertRaises(SyntaxError):
            scene.execute("def :")
        self.undo.assert_not_called()

    def test_disabled_undo_and_print_limit(self):
        self.undo.return_value = False
        value = scene.execute("print('Z'*20000)")
        self.assertIn("省略", value)
        self.assertLess(len(value), 16100)
        self.undo.assert_called_once_with(q=True, state=True)

    def test_fresh_namespace(self):
        scene.execute("abc=2")
        with self.assertRaisesRegex(RuntimeError, "NameError"):
            scene.execute("abc")


if __name__ == "__main__":
    unittest.main()
