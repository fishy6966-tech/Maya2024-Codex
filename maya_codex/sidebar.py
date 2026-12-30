"""Persist only deliberate changes to the left history pane, never dock resizes."""
import json
from pathlib import Path

from PySide2 import QtCore as C, QtWidgets as W


PREF = Path(__file__).resolve().parents[1] / "sidebar.json"
MIN_WIDTH = 192
DEFAULT_WIDTH = 232


class _Handle(W.QSplitterHandle):
    def mouseReleaseEvent(self, event):
        super().mouseReleaseEvent(event)
        self.splitter().flush()


class SidebarSplitter(W.QSplitter):
    saveFailed = C.Signal()

    def __init__(self, history, body):
        super().__init__(C.Qt.Horizontal)
        self.setObjectName("sidebarSplit")
        self.setChildrenCollapsible(False)
        self.setHandleWidth(5)
        self.setOpaqueResize(True)
        self.preference = PREF
        self.preferred_width = DEFAULT_WIDTH
        self.expanded = True
        try:
            values = json.loads(self.preference.read_text(encoding="utf-8-sig"))
            width = values.get("width")
            if type(width) is int and MIN_WIDTH <= width <= 32768:
                self.preferred_width = width
            if type(values.get("expanded")) is bool:
                self.expanded = values["expanded"]
        except (OSError, ValueError, AttributeError):
            pass
        self.pending = C.QTimer(self)
        self.pending.setSingleShot(True)
        self.pending.setInterval(300)
        self.pending.timeout.connect(self._write)
        history.setMinimumWidth(MIN_WIDTH)
        self.addWidget(history)
        self.addWidget(body)
        self.setStretchFactor(0, 0)
        self.setStretchFactor(1, 1)
        self.splitterMoved.connect(self._moved)

    def createHandle(self):
        handle = _Handle(self.orientation(), self)
        handle.setCursor(C.Qt.SplitHCursor)
        handle.setToolTip("拖动调整历史栏宽度")
        return handle

    def set_expanded(self, visible):
        changed = self.expanded != visible
        self.expanded = visible
        self.widget(0).setVisible(visible)
        self.restore_width()
        if changed:
            self._write()

    def restore_width(self):
        if self.count() != 2 or not self.expanded or self.widget(0).isHidden():
            return
        space = self.contentsRect().width() - self.handleWidth()
        width = max(MIN_WIDTH, min(self.preferred_width, space - self.widget(1).minimumWidth()))
        if self.sizes()[0] != width:
            self.setSizes([width, max(1, space-width)])

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.restore_width()

    def showEvent(self, event):
        super().showEvent(event)
        self.restore_width()

    def _moved(self, position, index):
        if self.expanded and index == 1:
            self.preferred_width = max(MIN_WIDTH, self.sizes()[0])
            self.pending.start()

    def flush(self):
        if self.pending.isActive():
            self._write()

    def _write(self):
        self.pending.stop()
        data = json.dumps(dict(width=self.preferred_width, expanded=self.expanded)).encode("utf-8")
        target = C.QSaveFile(str(self.preference))
        if not target.open(C.QIODevice.WriteOnly):
            self.saveFailed.emit()
            return
        if target.write(data) != len(data):
            target.cancelWriting()
            self.saveFailed.emit()
        elif not target.commit():
            self.saveFailed.emit()
