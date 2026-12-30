"""Regression checks for the saved Maya workspace restored after uninstall."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import setup_panel


class SetupTests(unittest.TestCase):
    def test_uninstall_workspace_with_shared_and_standalone_tabs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            scripts = root / "scripts"
            folder = root / "prefs" / "workspaces"
            scripts.mkdir()
            folder.mkdir(parents=True)
            startup = scripts / "userSetup.py"
            original = b"# Other startup config\r\nready = True\r\n"
            startup.write_bytes(original)
            control = {"objectName": setup_panel.WORKSPACE_CONTROL, "uiScript": "old loader"}
            kept = {"objectName": "OtherPanel", "uiScript": "other loader"}
            shared = {"tabWidget": {"selectedIndex": 1, "controls": [control, kept]}}
            separate = {"tabWidget": {"selectedIndex": 0, "controls": [control]}}
            workspace = {"selectedShelf": "Other", "panels": [
                {"mainWindowPanel": True, "splitter": {"orientation": "horizontal", "children": [shared, separate]}},
                {"mainWindowPanel": False, "tabWidget": {"selectedIndex": 0, "controls": [control]}},
            ]}
            path = folder / "General.json"
            before = json.dumps(workspace).encode("utf-8")
            path.write_bytes(before)
            unrelated = folder / "Other.json"
            unrelated.write_bytes(b'{"panels":[]}')
            with patch.object(setup_panel, "ROOT", root):
                setup_panel.configure(startup)
                setup_panel.configure(startup, remove=True)
                setup_panel.clear_saved_workspaces(scripts)
                after = path.read_bytes()
                setup_panel.clear_saved_workspaces(scripts)
            self.assertEqual(after, path.read_bytes())
            self.assertEqual(startup.read_bytes(), original)
            self.assertEqual(unrelated.read_bytes(), b'{"panels":[]}')
            snapshot = list((root / "backup").glob("workspaces-before-remove-*/General.json"))
            self.assertEqual([p.read_bytes() for p in snapshot], [before])
            cleaned = json.loads(after)
            self.assertEqual(cleaned["selectedShelf"], "Other")
            self.assertEqual(len(cleaned["panels"]), 1)
            self.assertEqual(cleaned["panels"][0]["splitter"]["children"],
                             [{"tabWidget": {"selectedIndex": 0, "controls": [kept]}}])
