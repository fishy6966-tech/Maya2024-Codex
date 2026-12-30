"""Offline mayapy tests. All fixtures are isolated from the user's transcripts."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex.history import History


class HistoryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name) / "history"
        self.store = History(self.folder)
        self.messages = [{"role": "user", "text": "    你好   \n   Maya", "image": True},
                         {"role": "note", "text": "已执行。"},
                         {"role": "assistant", "text": "Hello!"}]

    def test_save_reopen(self):
        self.assertEqual(self.store.list(), [])
        self.assertFalse(self.folder.exists())
        key = self.store.save(None, self.messages, "model-a")
        restored = History(self.folder).load(key)
        self.assertEqual(restored["title"], "你好 Maya")
        self.assertEqual(restored["messages"], self.messages)
        self.assertEqual(restored["model"], "model-a")
        self.assertEqual(restored["count"], 2)
        self.assertNotIn("messages", self.store.list()[0])

    def test_manage_legacy_record_and_continue(self):
        key = self.store.save(None, self.messages)
        stamp = self.store.load(key)["updated_ns"]
        self.store.update(key, "title", "  新标题  ")
        self.store.update(key, "pinned", True)
        self.assertEqual(self.store.load(key)["updated_ns"], stamp)
        self.store.save(key, self.messages + self.messages)
        row = self.store.list(searchable=True)[0]
        self.assertEqual(row["title"], "新标题")
        self.assertTrue(row["pinned"])
        self.assertIn("Hello!", row["body"])
        self.assertNotIn("已执行", row["body"])
        self.store.update(key, "archived", True)
        self.assertFalse(self.store.load(key)["pinned"])
        self.assertTrue(self.store.load(key)["archived"])
        self.store.update(key, "archived", False)
        self.assertFalse(self.store.load(key)["archived"])
        self.assertEqual(self.store.load(key)["messages"], self.messages + self.messages)
        for field, value in (("title", "  "), ("pinned", 1), ("messages", "x")):
            with self.assertRaises(ValueError):
                self.store.update(key, field, value)

    def test_recent_first_and_delete(self):
        with patch("maya_codex.history.time.time_ns", side_effect=[10**18+i for i in range(3)]):
            a = self.store.save(None, self.messages)
            b = self.store.save(None, self.messages)
            self.assertEqual(self.store.list()[0]["id"], b)
            self.assertEqual(a, self.store.save(a, self.messages + self.messages))
        self.assertEqual([r["id"] for r in self.store.list()], [a, b])
        self.store.delete(a)
        self.assertEqual([r["id"] for r in self.store.list()], [b])

    def test_corrupt_files_skipped(self):
        key = self.store.save(None, self.messages)
        for i, payload in enumerate([b"not json", b"{}", b"[]", b"\xff"]):
            (self.folder / ("%032d.json" % i)).write_bytes(payload)
        self.assertEqual([r["id"] for r in self.store.list()], [key])
        self.assertEqual(len(list(self.folder.iterdir())), 5)

    def test_invalid_id_and_invalid_content(self):
        for path in ["../danger", r"C:\test", "abc", "", "F"*32, " " * 32, "..", 0]:
            with self.assertRaises(ValueError):
                self.store.delete(path)
            with self.assertRaises(ValueError):
                self.store.save(path, self.messages)
        with self.assertRaises(ValueError):
            self.store.save(None, [{"role":"system","text":"not stored"}])

    def test_no_image_or_unknown_metadata(self):
        key = self.store.save(None, [{"role": "user", "text": "hi", "image":"data:image/png,x",
                                      "token":"secret", "imageData":"content"}])
        raw = (self.folder / (key+".json")).read_text(encoding="utf8")
        self.assertNotIn("secret", raw)
        self.assertNotIn("image", raw)
        self.assertEqual(json.loads(self.store.context(self.messages)), [
            {"role":"user","text":"    你好   \n   Maya"}, {"role":"assistant","text":"Hello!"}])

    def test_atomic_failure(self):
        key = self.store.save(None, self.messages)
        with patch("maya_codex.history.os.replace", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                self.store.save(key, [])
        self.assertEqual(self.store.load(key)["messages"], self.messages)
        self.assertEqual(len(list(self.folder.iterdir())), 1)

    def test_context(self):
        self.assertEqual(self.store.context([]), "[]")
        q = {"role":"user","text":'\n"\\\x03字'*14000 + "last"}
        context = self.store.context(self.messages + [q, {"role":"system","text":"never"}])
        self.assertLessEqual(len(context),12000)
        self.assertTrue(json.loads(context)[-1]["text"].endswith("last"))
        short = self.store.context(self.messages * 300)
        self.assertLessEqual(len(short),12000)
        self.assertEqual(json.loads(short)[-1]["text"], "Hello!")


if __name__ == "__main__":
    unittest.main()
