"""Register just the Maya Codex menu. Existing Maya MCP and other hooks are preserved."""
import argparse
import json
from pathlib import Path
import os
import tempfile

ROOT = Path(__file__).resolve().parent
MAYA_VERSION = "2024"
WORKSPACE_CONTROL = "MayaCodexWorkspace"
START = b"# >>> MayaCodex panel >>>"
END = b"# <<< MayaCodex panel <<<"
LOADER = '''
def _install_maya_codex_panel():
    import sys, traceback
    import maya.cmds as cmds
    if cmds.about(batch=True) or cmds.about(version=True) != "2024":
        return
    try:
        path = {path!a}
        if path not in sys.path:
            sys.path.insert(0, path)
        from maya_codex import dock
        dock.install()
    except Exception:
        traceback.print_exc()
        cmds.warning("Could not load the Maya Codex panel.")
import maya.utils
maya.utils.executeDeferred(_install_maya_codex_panel)
'''.format(path=ROOT.as_posix()).encode("ascii")


def configure(path, remove=False):
    data = path.read_bytes() if path.exists() else b""
    if data.count(START) != data.count(END) or data.count(START) > 1:
        raise ValueError("Check the panel markers in userSetup.py before continuing.")
    block = START + LOADER + END + b"\n"
    if START in data:
        left, right = data.index(START), data.index(END) + len(END)
        if right <= left:
            raise ValueError("Invalid panel markers.")
        if data[right:right+2] == b"\r\n":
            right += 2
        elif data[right:right+1] == b"\n":
            right += 1
        new = data[:left] + (b"" if remove else block) + data[right:]
    elif remove:
        return
    else:
        new = data + (b"\n" if data and not data.endswith(b"\n") else b"") + block
    if new == data:
        return
    compile(new, str(path), "exec")
    path.parent.mkdir(parents=True, exist_ok=True)
    backups = ROOT / "backup"
    backups.mkdir(exist_ok=True)
    if data and not (backups / "userSetup.before-panel.py.bak").exists():
        (backups / "userSetup.before-panel.py.bak").write_bytes(data)
    atomic_write(path, new)


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        temp_path = Path(tmp.name)
        tmp.write(data)
    try:
        os.replace(temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)


def remove_workspace_control(node, *, keep_empty=False):
    """Return (changed, remove_node) for a Maya workspace layout node."""
    tab = node.get("tabWidget")
    if isinstance(tab, dict) and isinstance(tab.get("controls"), list):
        controls = tab["controls"]
        kept = [i for i, control in enumerate(controls)
                if not isinstance(control, dict) or control.get("objectName") != WORKSPACE_CONTROL]
        if len(kept) == len(controls):
            return False, False
        tab["controls"] = [controls[i] for i in kept]
        selected = tab.get("selectedIndex")
        if kept and type(selected) is int:
            tab["selectedIndex"] = min(sum(i < selected for i in kept), len(kept) - 1)
        return True, not kept and not keep_empty

    splitter = node.get("splitter")
    if not isinstance(splitter, dict) or not isinstance(splitter.get("children"), list):
        return False, False
    changed = False
    children = []
    for child in splitter["children"]:
        child_changed, remove = remove_workspace_control(child) if isinstance(child, dict) else (False, False)
        changed |= child_changed
        if not remove:
            children.append(child)
    if changed:
        splitter["children"] = children
    return changed, changed and not children and not keep_empty


def clear_saved_workspaces(scripts_dir):
    """Remove stale UI scripts that Maya otherwise runs after uninstall."""
    folder = scripts_dir.parent / "prefs" / "workspaces"
    updates = []
    for path in folder.glob("*.json"):
        if not path.is_file() or path.is_symlink():
            continue
        raw = path.read_bytes()
        if WORKSPACE_CONTROL.encode("ascii") not in raw:
            continue
        try:
            workspace = json.loads(raw.decode("utf-8-sig"))
            panels = workspace["panels"]
            if not isinstance(panels, list):
                raise ValueError("invalid panels")
        except (UnicodeError, ValueError, TypeError, KeyError) as exc:
            raise ValueError(f"Cannot read Maya workspace {path}") from exc
        changed = False
        kept = []
        for panel in panels:
            panel_changed, remove = (remove_workspace_control(panel, keep_empty=bool(panel.get("mainWindowPanel")))
                                     if isinstance(panel, dict) else (False, False))
            changed |= panel_changed
            if not remove:
                kept.append(panel)
        if changed:
            workspace["panels"] = kept
            updated = (json.dumps(workspace, ensure_ascii=False, indent=4) + "\n").encode("utf-8")
            updates.append((path, raw, updated))

    if updates:
        backups = ROOT / "backup"
        backups.mkdir(exist_ok=True)
        workspace_backup = Path(tempfile.mkdtemp(prefix="workspaces-before-remove-", dir=backups))
        for path, original, _ in updates:
            (workspace_backup / path.name).write_bytes(original)
        for path, _, updated in updates:
            atomic_write(path, updated)


def scripts_directory(explicit=None, interactive=False):
    if explicit is not None:
        return explicit.expanduser().resolve()

    custom = os.environ.get("MAYA_APP_DIR")
    if custom:
        maya_root = Path(custom)
    elif os.name == "nt":
        # Resolve Documents through Windows so redirected folders are supported.
        import ctypes
        documents = ctypes.create_unicode_buffer(32768)
        if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, documents) != 0:
            raise ValueError("Could not locate Documents. Use --scripts-dir.")
        maya_root = Path(documents.value) / "maya"
    else:
        raise ValueError("Use --scripts-dir to specify the Maya 2024 scripts directory.")

    version_root = maya_root / MAYA_VERSION
    profiles = {p.parent for p in version_root.glob("*/prefs") if p.is_dir()}
    if (version_root / "prefs").is_dir():
        profiles.add(version_root)
    if len(profiles) == 1:
        return profiles.pop() / "scripts"
    if not profiles:
        raise ValueError("Open Maya 2024 once to create its user profile, then close Maya and retry.")
    if not interactive:
        raise ValueError("Multiple Maya 2024 profiles found. Use --scripts-dir to choose one.")

    from PySide2 import QtWidgets
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    choices = [str(profile / "scripts") for profile in sorted(profiles)]
    selected, ok = QtWidgets.QInputDialog.getItem(
        None, "Maya Codex", "Choose the Maya 2024 profile you use.", choices, 0, False)
    if not ok:
        raise ValueError("Setup canceled.")
    return Path(selected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--remove", action="store_true")
    parser.add_argument("--scripts-dir", type=Path, help="Maya 2024 user scripts directory")
    parser.add_argument("--interactive", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        setup = scripts_directory(args.scripts_dir, args.interactive) / "userSetup.py"
        configure(setup, args.remove)
        if args.remove:
            clear_saved_workspaces(setup.parent)
    except (OSError, ValueError, SyntaxError) as exc:
        parser.exit(1, f"Panel setup failed: {exc}\n")
    print("Panel loader removed" if args.remove else "Panel loader installed", setup)
