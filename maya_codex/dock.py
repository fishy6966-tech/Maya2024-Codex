"""WorkspaceControl, main menu, and a compact toggle on Maya's right edge."""
import sys
from pathlib import Path

import maya.cmds as cmds
from maya import OpenMayaUI as omui
from PySide2 import QtCore, QtWidgets
import shiboken2

from .protocol import ROOT, VERSION
from .panel import Panel
from .controller import Controller
from .edge import Edge, valid

NAME = "MayaCodexWorkspace"
MENU = "MayaCodexMenu"
LABEL = "Codex AI"
PANEL = None
EDGE = None
QUIT_JOB = None
RESTORE = ("import sys; _mc_root = " + repr(Path(ROOT).as_posix()) +
           "; sys.path.insert(0, _mc_root) if _mc_root not in sys.path else None; "
           "from maya_codex import dock as _mc_dock; _mc_dock.populate()")


def populate():
    global PANEL
    if valid(PANEL):
        return PANEL
    ptr = omui.MQtUtil.findControl(NAME)
    if not ptr:
        return
    host = shiboken2.wrapInstance(int(ptr), QtWidgets.QWidget)
    panel = Panel(host)
    layout = host.layout() or QtWidgets.QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.addWidget(panel)
    panel.controller = Controller(panel)
    PANEL = panel
    panel.show()
    return panel


def show(*_):
    if valid(EDGE):
        EDGE.used = True
        EDGE.reveal()
    if not cmds.workspaceControl(NAME, exists=True):
        cmds.workspaceControl(NAME, label=LABEL, retain=True, initialWidth=620,
                              minimumWidth=310, loadImmediately=True, uiScript=RESTORE,
                              dockToMainWindow=("right", False))
    if not valid(PANEL) or not PANEL.isVisible():
        cmds.workspaceControl(NAME, edit=True, restore=True)
    panel = populate()
    if panel and not panel.controller.approvals:
        panel.editor.setFocus()
    if valid(EDGE):
        EDGE.sync()
    return panel


def reset_position(*_):
    show()
    cmds.workspaceControl(NAME, edit=True, dockToMainWindow=("right",False))
    cmds.workspaceControl(NAME, edit=True, restore=True)


def hide(*_):
    if valid(EDGE):
        EDGE.used = True
        EDGE.slide(False)


def toggle(*_):
    if valid(EDGE):
        EDGE.toggle_panel()
    else:
        show()


def history(*_):
    panel = show()
    if panel.controller.busy:
        panel.notify("正在生成。结束本轮后即可查看历史。")
    else:
        panel.controller.list_chats()


def reconnect(*_):
    panel = show()
    if panel.controller.busy:
        panel.notify("请先停止当前对话再重新连接。")
        return
    panel.controller.connect_server()
    panel.notify("正在重新连接，将保留当前文字记录。")


def help_page(*_):
    import os
    os.startfile(str(Path(ROOT) / "使用说明.txt"))


def _shutdown(*_):
    global QUIT_JOB
    QUIT_JOB = None
    if valid(EDGE):
        EDGE.shutdown()
    if valid(PANEL) and valid(PANEL.controller):
        PANEL.controller.close()


def install(*_):
    global EDGE, QUIT_JOB
    if cmds.about(batch=True):
        return
    if not cmds.menu(MENU, exists=True):
        menu = cmds.menu(MENU, label=LABEL, parent="MayaWindow", tearOff=False)
        cmds.menuItem(parent=menu, label="展开 / 收起聊天面板", command=toggle)
        cmds.menuItem(parent=menu, label="历史对话", command=history)
        cmds.menuItem(parent=menu, label="停靠到右侧", command=reset_position)
        cmds.menuItem(parent=menu, divider=True)
        cmds.menuItem(parent=menu, label="重新连接 Codex", command=reconnect)
        cmds.menuItem(parent=menu, label="使用说明   ·   " + VERSION, command=help_page)
    if not valid(EDGE):
        window = shiboken2.wrapInstance(int(omui.MQtUtil.mainWindow()),QtWidgets.QMainWindow)
        EDGE = Edge(window, sys.modules[__name__])
    if QUIT_JOB is None:
        QUIT_JOB = cmds.scriptJob(event=["quitApplication", _shutdown], runOnce=True)


def unload():
    global PANEL, EDGE, QUIT_JOB
    if QUIT_JOB is not None and cmds.scriptJob(exists=QUIT_JOB):
        cmds.scriptJob(kill=QUIT_JOB)
    QUIT_JOB = None
    if valid(EDGE):
        EDGE.dispose()
    EDGE = None
    if valid(PANEL):
        PANEL.controller.close()
    PANEL = None
    if cmds.workspaceControl(NAME,exists=True):
        cmds.deleteUI(NAME)
    if cmds.menu(MENU,exists=True):
        cmds.deleteUI(MENU, menu=True)
