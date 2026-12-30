"""Regressions around Maya's global undo history."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex.undo import TurnUndo


class Queue:
    def __init__(self):
        self.stack = ["original"]
        self.redo = []
        self.enabled = True

    def undoInfo(self, query, **kwargs):
        if "state" in kwargs:
            return self.enabled
        if "undoQueueEmpty" in kwargs:
            return not self.stack
        if "undoName" in kwargs:
            return self.stack[-1]
        if "redoName" in kwargs:
            return self.redo[-1]
        raise AssertionError(kwargs)

    def write(self, *, chunk_name):
        self.stack.append(chunk_name)

    def undo(self):
        self.redo.append(self.stack.pop())


class TestUndo(unittest.TestCase):
    def setUp(self):
        self.cmds = Queue()
        self.turn = TurnUndo(self.cmds)

    def test_multiple_chunks_and_empty_query(self):
        self.turn.perform(self.cmds.write)
        self.turn.perform(lambda chunk_name: None)
        self.turn.perform(self.cmds.write)
        self.assertEqual(len(set(self.turn.names)), 2)
        self.assertEqual(self.turn.undo(), 2)
        self.assertEqual(self.turn.undo(), 0)
        self.assertEqual(self.cmds.stack, ["original"])

    def test_manual_edit_after_last_call(self):
        self.turn.perform(self.cmds.write)
        self.assertTrue(self.turn.available())
        self.cmds.stack.append("other")
        self.assertEqual(self.turn.undo(), 0)
        self.assertEqual(self.cmds.stack[-1], "other")

    def test_interleaved_manual_edit(self):
        self.turn.perform(self.cmds.write)
        self.cmds.stack.append("other")
        self.turn.perform(self.cmds.write)
        self.assertFalse(self.turn.available())
        self.assertEqual(self.turn.undo(), 0)
        self.assertEqual(len(self.cmds.stack), 4)

    def test_empty_write_never_touches_previous_turn(self):
        self.turn.perform(self.cmds.write)
        self.turn.clear()
        self.turn.perform(lambda chunk_name: None)
        self.assertEqual(self.turn.undo(), 0)
        self.assertEqual(len(self.cmds.stack), 2)

    def test_disabled_or_flushed(self):
        self.turn.perform(self.cmds.write)
        self.cmds.enabled = False
        self.assertEqual(self.turn.undo(), 0)
        self.cmds.enabled = True
        self.turn.clear()
        self.turn.perform(self.cmds.write)
        self.cmds.stack.clear()
        self.assertEqual(self.turn.undo(), 0)

    def test_error_with_partial_changes(self):
        def fail(*, chunk_name):
            self.cmds.write(chunk_name=chunk_name)
            raise RuntimeError("test")
        with self.assertRaises(RuntimeError):
            self.turn.perform(fail)
        self.assertEqual(self.turn.undo(), 1)
        self.assertEqual(self.cmds.stack, ["original"])
