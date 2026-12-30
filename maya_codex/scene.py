"""The in-process Maya tools. Call on Maya's main thread, never the RPC thread.

execute() is intentionally a trusted operation. Only pass code the user has
just inspected and approved. Executed Python has the user's OS permissions.
"""
from __future__ import annotations

import ast
import base64
import contextlib
import io
import json
from pathlib import Path
import tempfile
import traceback


def _selection(cmds):
    # Leave component ranges compact, e.g. pCube1.vtx[0:9999].
    return cmds.ls(selection=True, long=True) or []


def stamp() -> tuple:
    """Best-effort guard against switching scenes/selections during a prompt."""
    import maya.cmds as cmds
    import maya.api.OpenMaya as om

    # Untitled scenes have identical file names. The default node's handle
    # distinguishes successive new scenes without setting up global callbacks.
    nodes = om.MSelectionList()
    nodes.add("defaultRenderGlobals")
    identity = om.MObjectHandle(nodes.getDependNode(0)).hashCode()
    return (
        identity, cmds.file(q=True, sceneName=True), tuple(_selection(cmds)),
        cmds.currentTime(q=True), cmds.file(q=True, modified=True),
        cmds.undoInfo(q=True, undoName=True) if cmds.undoInfo(q=True, state=True) else None,
    )


def summary() -> str:
    """Read-only scene inventory. No project paths, script contents or log output."""
    import maya.cmds as cmds
    import maya.api.OpenMaya as om

    selected = _selection(cmds)
    roots = cmds.ls(assemblies=True, long=True) or []
    fps = om.MTime(1, om.MTime.kSeconds).asUnits(om.MTime.uiUnit())
    info = {
        "maya": cmds.about(version=True),
        "scene": Path(cmds.file(q=True, sceneName=True) or "untitled").name,
        "modified": cmds.file(q=True, modified=True),
        "units": {
            "linear": cmds.currentUnit(q=True, linear=True),
            "angle": cmds.currentUnit(q=True, angle=True),
            "time": cmds.currentUnit(q=True, time=True),
            "up": cmds.upAxis(q=True, axis=True),
        },
        "fps": round(fps, 6),
        "frame": cmds.currentTime(q=True),
        "playback": [cmds.playbackOptions(q=True, minTime=True),
                     cmds.playbackOptions(q=True, maxTime=True)],
        "selection": selected[:50],
        "selectionEntries": len(selected),
        "topLevel": roots[:60],
        "rootCount": len(roots),
        "counts": {kind: len(cmds.ls(type=kind, noIntermediate=True) or [])
                   for kind in ("transform", "mesh", "joint", "nurbsCurve", "nurbsSurface",
                                "camera", "light", "shadingEngine")},
    }
    return json.dumps(info, ensure_ascii=False, separators=(",", ":"))


def capture() -> str:
    """Read the active model viewport only. Return a bounded RGB PNG data URI."""
    import maya.cmds as cmds
    from maya import OpenMaya, OpenMayaUI
    from PySide2 import QtCore, QtGui

    visible = cmds.getPanel(visiblePanels=True) or []
    if not any(cmds.getPanel(typeOf=p) == "modelPanel" for p in visible):
        raise RuntimeError("请先显示 Maya 三维视口，点击要截取的视图后重试。")
    view = OpenMayaUI.M3dView.active3dView()
    width, height = view.portWidth(), view.portHeight()
    if min(width, height) < 2:
        raise RuntimeError("当前视口尺寸过小，无法截图。")

    # Use Maya's native pixel conversion to avoid dereferencing unmanaged
    # pointers in Python. The temporary PNG is removed before we return.
    pixels = OpenMaya.MImage()
    pixels.create(width, height)
    view.readColorBuffer(pixels, True)
    with tempfile.TemporaryDirectory(prefix="MayaCodex-") as temp:
        path = (Path(temp) / "view.png").as_posix()
        pixels.writeToFile(path, "png")
        image = QtGui.QImage(path)
    if image.isNull():
        raise RuntimeError("无法读取三维视口，请激活视口后重试。")
    # The viewport background can have a zero alpha channel despite valid RGB.
    image = image.convertToFormat(QtGui.QImage.Format_RGB32)
    if max(image.width(), image.height()) > 1280:
        image = image.scaled(1280, 1280, QtCore.Qt.KeepAspectRatio,
                             QtCore.Qt.SmoothTransformation)
    buffer = QtCore.QBuffer()
    if not buffer.open(QtCore.QIODevice.WriteOnly) or not image.save(buffer, "PNG"):
        raise RuntimeError("视口截图编码失败。")
    buffer.close()
    return "data:image/png;base64," + base64.b64encode(bytes(buffer.data())).decode("ascii")


class _Output(io.StringIO):
    """Cap captured prints without sending large logs to the conversation."""
    LIMIT = 16000

    def write(self, value):
        left = self.LIMIT - self.tell()
        if left > 0:
            super().write(value[:left])
        if left >= 0 and len(value) > left:
            super().write("\n…（其余输出已省略）")
        return len(value)


def execute(code: str, *, chunk_name="Maya Codex") -> str:
    """Run one approved snippet in a new namespace. No automatic retry/rollback."""
    import maya.cmds as cmds
    import maya.api.OpenMaya as om
    import maya.mel as mel

    filename = "<Maya Codex>"
    ast_tree = ast.parse(code, filename, "exec")
    last = None
    if ast_tree.body and isinstance(ast_tree.body[-1], ast.Expr):
        last = compile(ast.Expression(ast_tree.body.pop().value), filename, "eval")
    script = compile(ast_tree, filename, "exec")
    env = {"__name__": "__maya_codex__", "cmds": cmds, "om": om, "mel": mel}
    output = _Output()
    # Deliberately leave the user's undo preference alone. One named chunk
    # groups operations where Maya supports undo. File I/O cannot be undone.
    undo = bool(cmds.undoInfo(q=True, state=True))
    if undo:
        cmds.undoInfo(openChunk=True, chunkName=chunk_name)
    try:
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            exec(script, env)
            if last is not None:
                result = eval(last, env)
                if result is not None:
                    print(result)
    except (Exception, SystemExit) as exc:
        lines = [f.lineno for f in traceback.extract_tb(exc.__traceback__) if f.filename == filename]
        where = f"第 {lines[-1]} 行 " if lines else ""
        raise RuntimeError(
            f"{where}{type(exc).__name__}: {str(exc)[:2000]}\n"
            f"{output.getvalue()[:2000]}\n部分操作可能已生效，请检查场景。"
        ) from exc
    finally:
        if undo:
            cmds.undoInfo(closeChunk=True)
    return output.getvalue().strip() or "脚本执行完成。"
