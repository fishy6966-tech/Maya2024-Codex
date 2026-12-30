"""Maya Codex dock contents. All methods run on Maya's GUI thread."""
import html
from PySide2 import QtCore as C, QtGui as G, QtWidgets as W

from . import routine, sidebar, providers, gateways

Qt = C.Qt
INK, MUTED, ACCENT = "#eeeeee", "#cacaca", "#e0e0e0"
FONT = "Microsoft YaHei UI"

_STYLE = """
/* Match the window, button and input roles in Maya 2024's dark palette. */
QWidget#MayaCodexBody {background:#444444;}
#MayaCodexBody QTextBrowser {selection-background-color:#707070; selection-color:white;}
#MayaCodexBody QWidget {color:#eeeeee; font:13px "Microsoft YaHei UI";}
#MayaCodexBody QLabel, #MayaCodexBody QTextBrowser,
#MayaCodexBody QScrollArea, #MayaCodexBody QWidget#intro {background:transparent; border:0;}
#MayaCodexBody QFrame#head {background:#383838; border-bottom:1px solid #292929;}
#MayaCodexBody QPushButton {
    color:#eeeeee; border:1px solid transparent; border-radius:3px; background:transparent;
    padding:0;
}
#MayaCodexBody QPushButton:hover, #MayaCodexBody QPushButton:focus {background:#616161;}
#MayaCodexBody QPushButton:pressed {background:#2b2b2b;}
#MayaCodexBody QPushButton:disabled {color:#959595;}
#MayaCodexBody QPushButton#send, #MayaCodexBody QPushButton#accept {
    background:#bdbdbd; color:#222222; font-weight:bold;
}
#MayaCodexBody QPushButton#send:hover, #MayaCodexBody QPushButton#accept:hover {background:#f3f3f3;}
#MayaCodexBody QPushButton#send:disabled {background:#4b4b4b;}
#MayaCodexBody QPushButton#undoTurn {background:#5d5d5d; color:#eeeeee;
    border:1px solid #303030; border-radius:3px; font-size:12px; padding:0 8px;}
#MayaCodexBody QPushButton#undoTurn:hover {background:#707070; border-color:#ababab;}
#MayaCodexBody QPushButton#undoTurn:pressed {background:#333333;}
#MayaCodexBody QPushButton#undoTurn:disabled {background:#424242; color:#aaaaaa; border-color:#555555;}
#MayaCodexBody QPushButton#deny {background:#5d5d5d;}
#MayaCodexBody QPushButton#deny:hover {background:#6b6b6b;}
#MayaCodexBody QPushButton#suggest {background:#5d5d5d; border:1px solid #333333; border-radius:3px;}
#MayaCodexBody QPushButton#suggest:hover, #MayaCodexBody QPushButton#suggest:focus {
    border-color:#9a9a9a; background:#686868;
}
#MayaCodexBody QPushButton#view:checked, #MayaCodexBody QPushButton#history:checked {background:#282828;}
#MayaCodexBody QLineEdit#historySearch {padding:5px 9px; background:#2b2b2b; border:1px solid #262626;
    border-radius:3px; selection-background-color:#6d6d6d;}
#MayaCodexBody QLineEdit#historySearch:focus {border-color:#aaaaaa;}
#MayaCodexBody QFrame#historyRow {background:transparent; border-radius:6px;}
#MayaCodexBody QFrame#historyRow:hover {background:#505050;}
#MayaCodexBody QFrame#historyRow[current="true"] {background:#525252;}
#MayaCodexBody QPushButton#openChat:hover {background:transparent;}
#MayaCodexBody QPushButton#more:hover {background:#666;}
#MayaCodexBody QPushButton#confirmDelete {color:#1b1b1b; background:#cccccc; font-weight:bold;}
#MayaCodexBody QPushButton#confirmDelete:hover {background:#efefef;}
#MayaCodexBody QLabel#notice {background:#333333; color:#ebebeb; padding:8px 14px; font-size:12px;}
#MayaCodexBody QLabel#empty {color:#d5d5d5; font-size:13px;}
#MayaCodexBody QWidget#historyPane {background:#373737;}
#MayaCodexBody QSplitter#sidebarSplit::handle:horizontal {
    background:qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #373737, stop:0.39 #373737,
        stop:0.4 #252525, stop:0.6 #252525, stop:0.61 #444444, stop:1 #444444);
}
#MayaCodexBody QSplitter#sidebarSplit::handle:horizontal:hover,
#MayaCodexBody QSplitter#sidebarSplit::handle:horizontal:pressed {background:#929292;}
#MayaCodexBody QPushButton#sideNew {text-align:left; padding-left:8px; border-radius:5px;}
#MayaCodexBody QPushButton#sideNew:hover {background:#505050;}
#MayaCodexBody QWidget#historyRows {background:#373737;}
#MayaCodexBody QFrame#composer {background:#2b2b2b; border:1px solid #252525; border-radius:3px;}
#MayaCodexBody QFrame#composer[active="true"] {border-color:#aaaaaa;}
#MayaCodexBody QPlainTextEdit {
    border:0; background:transparent; padding:0; selection-background-color:#6d6d6d; selection-color:white;
}
#MayaCodexBody QPlainTextEdit#script {background:#2b2b2b; border:1px solid #252525;
    border-radius:3px; font:13px "Consolas"; padding:5px;}
#MayaCodexBody QComboBox {background:transparent; border:0; padding:1px 4px;
    color:#dddddd; font-size:12px; min-width:0;}
#MayaCodexBody QComboBox:hover {background:#505050; border-radius:3px;}
#MayaCodexBody QComboBox:disabled {color:#a1a1a1;}
#MayaCodexBody QComboBox QAbstractItemView {background:#373737; color:#eeeeee;
    selection-background-color:#606060; border:1px solid #6e6e6e; outline:0;}
#MayaCodexBody QLabel#title {font-size:16px; font-weight:bold;}
#MayaCodexBody QPushButton#effort {font-size:12px; padding:0 19px 0 21px; color:#ddd;}
#MayaCodexBody QPushButton#effort:hover {background:#505050;}
#MayaCodexBody QPushButton#permission {font-size:12px; padding:0 22px 0 26px; color:#ddd;}
#MayaCodexBody QPushButton#permission[full="true"] {background:#606060; color:white; font-weight:bold;}
#MayaCodexBody QPushButton#permission:hover {background:#666;}
#MayaCodexBody QPushButton#historyTab {color:#ccc; font-size:12px; padding:3px 10px; border-radius:5px;}
#MayaCodexBody QPushButton#historyTab:checked {background:#303030; color:white;}
#MayaCodexBody QLabel#section {font-size:12px; color:#ccc; padding:7px 6px 1px;}
#MayaCodexBody QLabel#hint {font-size:11px; color:#c5c5c5;}
#MayaCodexBody QLabel#attachment {font-size:12px; color:#ececec;}
#MayaCodexBody QScrollBar:vertical {background:transparent; width:8px; margin:0;}
#MayaCodexBody QScrollBar::handle:vertical {background:#6e6e6e; border-radius:3px; min-height:30px;}
#MayaCodexBody QScrollBar::add-line:vertical, #MayaCodexBody QScrollBar::sub-line:vertical {height:0;}
#MayaCodexBody QScrollBar::add-page:vertical, #MayaCodexBody QScrollBar::sub-page:vertical {background:transparent;}
"""


_MENU = """
QMenu {background:#343434; color:#eeeeee; border:1px solid #626262; padding:5px;
       font:13px "Microsoft YaHei UI";}
QMenu::item {padding:7px 18px 7px 28px; border-radius:4px;}
QMenu::item:selected {background:#555555;}
QMenu::separator {height:1px; margin:4px 6px; background:#555555;}
"""


def _layout(container, margins, gap, horizontal=False):
    box = (W.QHBoxLayout if horizontal else W.QVBoxLayout)(container)
    box.setContentsMargins(*margins)
    box.setSpacing(gap)
    return box


def _label(text, name="", center=False):
    lab = W.QLabel()
    lab.setTextFormat(Qt.PlainText)
    lab.setText(text)
    lab.setObjectName(name)
    if center:
        lab.setAlignment(Qt.AlignCenter)
    return lab


def _glyph(p, name, x, y, color):
    """Vector icons in an 18px box. No icon fonts or image files needed."""
    p.save()
    p.translate(x, y)
    p.setPen(G.QPen(G.QColor(color), 1.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    lines = {
        "new": [(9,3,9,15),(3,9,15,9)],
        "back": [(3,9,15,9),(8,4,3,9),(8,14,3,9)],
        "trash": [(3,5,15,5),(7,2,11,2),(4,5,5,15),(5,15,13,15),(13,15,14,5),
                  (8,8,8,12),(10,8,10,12)],
        "send": [(9,15,9,3),(3,9,9,3),(15,9,9,3)],
        "next": [(4,9,14,9),(10,5,14,9),(10,13,14,9)],
        "down": [(5,7,9,11),(9,11,13,7)],
        "tree": [(3,3,3,13),(3,5,8,5),(3,13,8,13),(9,5,15,5),(9,13,15,13)],
        "focus": [(2,6,2,2),(2,2,6,2),(12,2,16,2),(16,2,16,6),
                  (16,12,16,16),(16,16,12,16),(6,16,2,16),(2,16,2,12)],
        "refresh": [(15,2,15,7),(15,7,10,7)]
    }
    for line in lines.get(name, ()):
        p.drawLine(*line)
    if name == "refresh":
        p.drawArc(C.QRectF(2.5,2.5,13,13), 25*16, 292*16)
    if name == "history":
        p.drawRoundedRect(C.QRectF(1,2,16,14), 2, 2)
        p.drawLine(6,2,6,16)
    if name == "more":
        p.setPen(Qt.NoPen)
        p.setBrush(G.QColor(color))
        for pos in (3,9,15):
            p.drawEllipse(C.QPointF(pos,9), 1.5, 1.5)
    if name == "shield":
        path = G.QPainterPath(C.QPointF(9,1.5))
        path.lineTo(15,4)
        path.lineTo(15,8)
        path.quadTo(15,13,9,16.5)
        path.quadTo(3,13,3,8)
        path.lineTo(3,4)
        path.closeSubpath()
        p.drawPath(path)
    if name == "unlock":
        p.drawRoundedRect(C.QRectF(3,8,12,8), 1.5, 1.5)
        p.drawArc(C.QRectF(5,1,8,8), 0,180*16)
        p.drawLine(5,5,5,8)
        p.drawLine(9,11,9,13)
    if name == "login":
        p.drawEllipse(C.QRectF(6,2,6,6))
        p.drawArc(C.QRectF(2.5,10,13,10), 0, 180*16)
    if name == "view":
        p.drawRoundedRect(C.QRectF(1.5,4,15,11.5), 2, 2)
        p.drawEllipse(C.QRectF(6,7,6,6))
        p.drawLine(7,2,11,2)
    if name == "focus":
        p.drawEllipse(C.QRectF(6,6,6,6))
    if name == "stop":
        p.setBrush(G.QColor(color))
        p.drawRoundedRect(C.QRectF(5,5,8,8), 1, 1)
    p.restore()


class _Button(W.QPushButton):
    def __init__(self, glyph, label, prompt=""):
        super().__init__()
        self.glyph = glyph
        self.prompt = prompt
        self.setAccessibleName(label)
        self.setToolTip(prompt or label)
        self.setObjectName("suggest" if prompt else glyph)
        self.setCursor(Qt.PointingHandCursor)
        self.setAutoDefault(False)
        if prompt:
            self.setFixedHeight(38)
            self.setSizePolicy(W.QSizePolicy.Expanding, W.QSizePolicy.Fixed)
        else:
            self.setFixedSize(30, 30)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        y = (self.height()-18)//2
        if self.prompt:
            _glyph(p, self.glyph, 12, y, ACCENT)
            p.setPen(G.QColor(INK))
            p.drawText(self.rect().adjusted(40,0,-35,0), Qt.AlignVCenter | Qt.AlignLeft, self.accessibleName())
            _glyph(p, "next", self.width()-30, y, MUTED)
        else:
            color = "#252525" if self.objectName() == "send" else "#d5d5d5"
            if self.isChecked():
                color = ACCENT
            if not self.isEnabled():
                color = "#9c9c9c"
            _glyph(p, self.glyph, (self.width()-18)//2, y, color)
        p.end()


class _Permissions(W.QPushButton):
    def __init__(self):
        super().__init__()
        self.setObjectName("permission")
        self.setAutoDefault(False)
        self.setFixedSize(114, 26)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        color = INK if self.isEnabled() else "#aaa"
        _glyph(p, "unlock" if self.property("full") else "shield", 5, 4, color)
        _glyph(p, "down", self.width()-22, 4, color)
        p.end()


class _EffortButton(W.QPushButton):
    def __init__(self):
        super().__init__()
        self.setObjectName("effort")
        self.setFixedHeight(28)
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        color = "#dedede" if self.isEnabled() else "#999999"
        p.setPen(G.QPen(G.QColor(color), 1.8, Qt.SolidLine, Qt.RoundCap))
        for x, y in ((6,16), (10,13), (14,10)):
            p.drawLine(x, 19, x, y)
        _glyph(p, "down", self.width()-19, 5, color)
        p.end()


class _HistoryMore(_Button):
    """Show the last update until the pointer is over the action."""
    def __init__(self, updated):
        super().__init__("more", "更多操作")
        self.setFixedWidth(40)
        date = C.QDate.fromString(updated[:10], "yyyy-MM-dd")
        self.when = updated[11:16] if date == C.QDate.currentDate() else date.toString("M/d")

    def paintEvent(self, event):
        if not self.when or self.underMouse() or self.hasFocus():
            return super().paintEvent(event)
        p = G.QPainter(self)
        font = G.QFont(FONT)
        font.setPixelSize(11)
        p.setFont(font)
        p.setPen(G.QColor(MUTED))
        p.drawText(self.rect(), Qt.AlignCenter, self.when)
        p.end()


class _HistoryOpen(W.QPushButton):
    """Single line, with a text snippet for matches within a conversation."""
    def __init__(self, item, current):
        super().__init__()
        self.title = " ".join(item["title"].split()) or "未命名对话"
        self.key = item["id"]
        self.body = item.get("body", "")
        self.subtitle = "{}   ·   {} 条消息".format(item["updated"], item["count"])
        self.detail = ""
        self.setToolTip("<qt>" + html.escape(self.title) + "<br/>" + html.escape(self.subtitle) + "</qt>")
        self.current = current
        self.setObjectName("openChat")
        self.setAccessibleName(("当前对话 " if current else "打开对话 ") + self.title)
        self.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Expanding)
        self.setAutoDefault(False)
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, event):
        super().paintEvent(event)
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        lines = [(self.title, 9, 5 if self.detail else (self.height()-21)//2, 13, INK)]
        if self.detail:
            lines.append((self.detail, 9, 25, 11, MUTED))
        for text, x, y, size, color in lines:
            font = G.QFont(FONT)
            font.setPixelSize(size)
            p.setFont(font)
            p.setPen(G.QColor(color))
            rect = C.QRect(x, y, max(1, self.width()-x-1), 21)
            value = p.fontMetrics().elidedText(text, Qt.ElideRight, rect.width())
            p.drawText(rect, Qt.AlignLeft | Qt.AlignVCenter | Qt.TextSingleLine, value)
        p.end()


class _Cube(W.QWidget):
    def __init__(self):
        super().__init__()
        self.setFixedSize(148, 94)

    def paintEvent(self, event):
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.translate(74, 60)
        p.setPen(G.QPen(G.QColor("#5a5a5a"), 1))
        for i in range(-2, 3):
            for s in (-1, 1):
                p.drawLine(-36+12*i, s*(18+6*i), 36+12*i, s*(-18+6*i))
        p.setPen(G.QPen(G.QColor("#cdcdcd"), 1.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for fill, pts in (
            ("#727272", [(-26,-40),(0,-27),(0,13),(-26,0)]),
            ("#515151", [(26,-40),(0,-27),(0,13),(26,0)]),
            ("#979797", [(-26,-40),(0,-53),(26,-40),(0,-27)]),
        ):
            p.setBrush(G.QColor(fill))
            p.drawPolygon(G.QPolygonF([C.QPointF(*pt) for pt in pts]))
        p.end()


class _Composer(W.QPlainTextEdit):
    submit = C.Signal()
    focused = C.Signal(bool)

    def __init__(self):
        super().__init__()
        self._preedit = False
        self.setTabChangesFocus(True)
        self.setWordWrapMode(G.QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.setMinimumHeight(46)
        self.setMaximumHeight(125)
        self.textChanged.connect(self._grow)

    def _grow(self):
        lines = self.document().documentLayout().documentSize().height()
        self.setFixedHeight(max(46, min(125, int(self.fontMetrics().lineSpacing()*lines)+14)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if event.size().width() != event.oldSize().width():
            self._grow()

    def inputMethodEvent(self, event):
        self._preedit = bool(event.preeditString())
        super().inputMethodEvent(event)

    def focusInEvent(self, event):
        super().focusInEvent(event)
        self.focused.emit(True)

    def focusOutEvent(self, event):
        self._preedit = False
        super().focusOutEvent(event)
        self.focused.emit(False)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key_Return, Qt.Key_Enter) and not self._preedit:
            if event.modifiers() & Qt.ShiftModifier:
                self.insertPlainText("\n")
            elif not event.isAutoRepeat():
                self.submit.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class _Models(W.QComboBox):
    def paintEvent(self, event):
        opt = W.QStyleOptionComboBox()
        self.initStyleOption(opt)
        opt.subControls = W.QStyle.SC_ComboBoxFrame
        p = W.QStylePainter(self)
        p.drawComplexControl(W.QStyle.CC_ComboBox, opt)
        p.setRenderHint(G.QPainter.Antialiasing)
        color = "#dcdcdc" if self.isEnabled() else "#c5c5c5"
        p.setPen(G.QColor(color))
        text = self.fontMetrics().elidedText(self.currentText(), Qt.ElideRight, self.width()-28)
        p.drawText(self.rect().adjusted(4,0,-22,0), Qt.AlignVCenter | Qt.AlignLeft, text)
        _glyph(p, "down", self.width()-19, (self.height()-18)//2, color)
        p.end()


class Panel(W.QWidget):
    historyRequested = C.Signal()
    chatSelected = C.Signal(str)
    chatDeleted = C.Signal(str)
    chatEdited = C.Signal(str, str, object)
    submitted = C.Signal(str, bool)
    stopped = C.Signal()
    newChat = C.Signal()
    login = C.Signal()
    providerChanged = C.Signal(str, bool)
    gatewayChanged = C.Signal(str, object, str)
    refresh = C.Signal()
    modelChanged = C.Signal(str)
    effortChanged = C.Signal(str)
    decision = C.Signal(str, bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MayaCodexBody")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setStyleSheet(_STYLE)
        self.setMinimumWidth(292)
        self._busy = False
        self._streaming = False
        self._pending = []
        self._status_text = ""
        self._sidebar = False
        split = _layout(self, (0,0,0,0), 0, True)
        self.history_page = self._history_page()
        self.history_page.hide()
        self.body = W.QWidget()
        self.body.setMinimumWidth(292)
        self.splitter = sidebar.SidebarSplitter(self.history_page, self.body)
        self.splitter.splitterMoved.connect(self._status_fit)
        self.splitter.saveFailed.connect(lambda: self.notify("无法保存侧栏布局，请检查插件目录的写入权限。"))
        split.addWidget(self.splitter, 1)
        self.fit_timer = C.QTimer(self)
        self.fit_timer.setSingleShot(True)
        self.fit_timer.timeout.connect(self._fit_history_dock)
        outer = _layout(self.body, (0,0,0,0), 0)
        head = W.QFrame()
        head.setObjectName("head")
        bar = _layout(head, (14,6,8,6), 4, True)
        self.history_btn = _Button("history", "展开侧栏  ·  Ctrl+K")
        self.history_btn.setCheckable(True)
        self.history_btn.clicked.connect(self._toggle_history)
        bar.addWidget(self.history_btn)
        self.dot = _label("●")
        self.dot.setFixedWidth(13)
        self.status = _label("")
        self.status.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        bar.addWidget(self.dot)
        bar.addWidget(self.status, 1)
        self.provider = "codex"
        self.gateway_profiles = {}
        self.account = _Button("login", "连接与账号")
        bar.addWidget(self.account)
        self.account.clicked.connect(self._open_provider_menu)
        self.reconnect = _Button("refresh", "刷新登录和模型，生成中点击将断开连接")
        self.new_btn = _Button("new", "新建对话")
        for button, sig in [(self.reconnect, self.refresh), (self.new_btn, self.newChat)]:
            bar.addWidget(button)
            button.clicked.connect(lambda checked=False, s=sig: s.emit())
        outer.addWidget(head)
        self.notice = _label("", "notice")
        self.notice.setWordWrap(True)
        self.notice.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        self.notice.hide()
        outer.addWidget(self.notice)
        self.notice_timer = C.QTimer(self)
        self.notice_timer.setSingleShot(True)
        self.notice_timer.timeout.connect(self.notice.hide)

        self.pages = W.QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.intro = self._intro()
        self.pages.addWidget(self.intro)
        self.chat = W.QTextBrowser()
        self.chat.setOpenLinks(False)
        self.chat.setOpenExternalLinks(False)
        self.chat.setWordWrapMode(G.QTextOption.WrapAtWordBoundaryOrAnywhere)
        self.chat.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.chat.setFrameShape(W.QFrame.NoFrame)
        self.chat.document().setDocumentMargin(15)
        self.pages.addWidget(self.chat)
        self.review = self._review()
        self.pages.addWidget(self.review)
        self.pages.currentChanged.connect(self._page_changed)

        self.entry = W.QWidget()
        box = _layout(self.entry, (11,6,11,9), 6)
        self.card = W.QFrame()
        self.card.setObjectName("composer")
        card = _layout(self.card, (8,8,8,8), 5)
        self.chip = _label("  将随本条消息发送当前视口截图", "attachment")
        self.chip.hide()
        card.addWidget(self.chip)
        self.editor = _Composer()
        self.editor.focused.connect(self._focus)
        self.editor.submit.connect(self._submit)
        self.editor.textChanged.connect(self._sync)
        card.addWidget(self.editor)
        controls = _layout(None, (0,0,0,0), 5, True)
        self.camera = _Button("view", "随本条消息发送当前 Maya 视口截图")
        self.camera.setCheckable(True)
        self.camera.toggled.connect(self.chip.setVisible)
        controls.addWidget(self.camera)
        self.models = _Models()
        self.models.setAccessibleName("选择模型")
        self.models.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Fixed)
        self.models.setFixedHeight(28)
        self.models.activated[int].connect(self._select)
        controls.addWidget(self.models, 1)
        self.effort_btn = _EffortButton()
        self.effort_btn.clicked.connect(self._choose_effort)
        self.set_efforts({}, None)
        controls.addWidget(self.effort_btn)
        controls.addStretch(0)
        self.send = _Button("send", "发送消息")
        self.send.clicked.connect(self._submit)
        controls.addWidget(self.send)
        card.addLayout(controls)
        box.addWidget(self.card)
        footer = _layout(None, (1, 1, 1, 0), 4, True)
        self.permission_btn = _Permissions()
        self.permission_btn.clicked.connect(self._permissions_menu)
        self.mode = routine.permission()
        self.editor.setToolTip("Enter 发送，Shift + Enter 换行")
        self.undo_btn = W.QPushButton("撤销本次")
        self.undo_btn.setObjectName("undoTurn")
        self.undo_btn.setAutoDefault(False)
        self.undo_btn.setCursor(Qt.PointingHandCursor)
        self.undo_btn.setFixedSize(86, 25)
        self.undo_btn.setEnabled(False)
        self.undo_btn.setToolTip("本轮暂无可撤销的场景修改")
        footer.addWidget(self.permission_btn)
        footer.addStretch(1)
        footer.addWidget(self.undo_btn)
        box.addLayout(footer)
        outer.addWidget(self.entry)
        self._show_permission()
        self._shortcuts = []
        for key, slot, parent in (("Ctrl+K", self._search_chats, self),
                                  ("Esc", self._history_escape, self.history_page)):
            shortcut = W.QShortcut(G.QKeySequence(key), parent)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)
            self._shortcuts.append(shortcut)
        self.set_provider("codex")
        self.set_status("正在连接…", False)
        self.set_models([], "")
        self._sync()

    def provider_label(self, provider):
        if provider == "codex":
            return "Codex"
        return (self.gateway_profiles.get(provider) or providers.PROVIDERS[provider]).label

    def set_provider(self, provider):
        self.provider = provider
        name = self.provider_label(provider)
        self.account.setToolTip("连接与账号 · " + name)
        self.editor.setPlaceholderText(f"向 {name} 提问，或描述一个操作…")
        self.editor.setAccessibleName(f"发送给 {name} 的消息")
        self.camera.setToolTip(f"将当前 Maya 视口截图随本条消息发送给 {name}")
        self._update_privacy()
        self.camera.setEnabled(provider != "deepseek")
        if provider == "deepseek":
            self.camera.setChecked(False)

    def _provider_menu(self):
        menu = W.QMenu(self)
        menu.setStyleSheet(_MENU)
        labels = [("codex", "Codex · ChatGPT 登录")]
        labels.extend((key, info.label) for key, info in providers.PROVIDERS.items())
        labels.extend((key, item.label) for key, item in self.gateway_profiles.items())
        first_custom = next(iter(self.gateway_profiles), None)
        for key, label in labels:
            if key == first_custom:
                menu.addSeparator()
            action = menu.addAction(label.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(key == self.provider)
            action.setData((key, False))
        if self.provider != "codex":
            menu.addSeparator()
            menu.addAction("更换当前 API Key…").setData((self.provider, True))
        menu.addSeparator()
        menu.addAction("添加自定义 API…").setData(("@add", False))
        if self.provider in self.gateway_profiles:
            menu.addAction("编辑当前自定义 API…").setData(("@edit", False))
        return menu

    def _open_provider_menu(self):
        if self._busy:
            return
        menu = self._provider_menu()
        action = menu.exec_(self.account.mapToGlobal(C.QPoint(0, self.account.height())))
        choice = action.data() if action else None
        menu.deleteLater()
        if not choice:
            return
        provider, edit_key = choice
        if provider in ("@add", "@edit"):
            self._edit_gateway("" if provider == "@add" else self.provider)
        elif provider == self.provider == "codex":
            self.login.emit()
        else:
            self.providerChanged.emit(provider, edit_key)

    def _edit_gateway(self, identifier):
        profile = self.gateway_profiles.get(identifier)
        dialog = W.QDialog(self)
        dialog.setWindowTitle("自定义模型 API")
        dialog.setMinimumWidth(430)
        layout = W.QFormLayout(dialog)
        label = W.QLineEdit(profile.label if profile else "")
        label.setMaxLength(60)
        protocol = W.QComboBox()
        for value, title in gateways.PROTOCOLS.items():
            protocol.addItem(title, value)
        if profile:
            protocol.setCurrentIndex(protocol.findData(profile.protocol))
        root = W.QLineEdit(profile.root if profile else "")
        root.setPlaceholderText("https://gateway.example/v1")
        model = W.QLineEdit(profile.model if profile else "")
        model.setPlaceholderText("留空时获取模型列表")
        network = W.QComboBox()
        network.addItem("使用系统网络设置", "system")
        network.addItem("直连", "direct")
        if profile:
            network.setCurrentIndex(network.findData(profile.network))
        key = W.QLineEdit()
        key.setEchoMode(W.QLineEdit.Password)
        key.setPlaceholderText("中转站分配的 Key，仅本次 Maya 会话")
        for name, widget in (("显示名称", label), ("API 协议", protocol), ("API 地址", root),
                             ("模型 ID", model), ("网络连接", network), ("API Key", key)):
            layout.addRow(name, widget)
        message = W.QLabel()
        message.setTextFormat(Qt.PlainText)
        message.setWordWrap(True)
        layout.addRow(message)
        buttons = W.QDialogButtonBox(W.QDialogButtonBox.Save | W.QDialogButtonBox.Cancel)
        buttons.button(W.QDialogButtonBox.Save).setText("保存并连接")
        buttons.button(W.QDialogButtonBox.Cancel).setText("取消")
        layout.addRow(buttons)

        def save():
            try:
                config = gateways.Gateway.parse(label.text(), protocol.currentData(),
                                                root.text(), model.text(), network.currentData())
            except ValueError as exc:
                message.setText(str(exc))
                return
            self.gatewayChanged.emit(identifier, config, key.text().strip())
            dialog.accept()

        buttons.accepted.connect(save)
        buttons.rejected.connect(dialog.reject)
        dialog.exec_()
        dialog.deleteLater()

    def prompt_api_key(self, label):
        value, ok = W.QInputDialog.getText(
            self, label, "API Key（仅本次 Maya 会话）", W.QLineEdit.Password)
        return value.strip() if ok else None

    def _show_permission(self):
        label = routine.MODES[self.mode]
        self.permission_btn.setText(label)
        self.permission_btn.setAccessibleName("选择权限，当前" + label)
        self.permission_btn.setProperty("full", self.mode == "full")
        if self.permission_btn.testAttribute(Qt.WA_WState_Polished):
            style = self.permission_btn.style()
            style.unpolish(self.permission_btn)
            style.polish(self.permission_btn)
        description = {"ask":"每次运行 Python 前都需要确认。",
                       "routine":"自动执行常规操作，其他脚本需确认。",
                       "full":"直接执行所有脚本，可访问本机文件和网络。"}[self.mode]
        self.permission_btn.setToolTip(description)
        self._update_privacy()

    def _update_privacy(self):
        name = self.provider_label(self.provider)
        self.privacy.setText(f"{name} 可按需读取场景摘要。\n" + self.permission_btn.toolTip())

    def _permission_menu(self):
        menu = W.QMenu(self)
        menu.setStyleSheet(_MENU)
        for mode, note in (("ask","每次运行前询问"), ("routine","自动执行常规操作"),
                           ("full","不再询问")):
            if mode == "full":
                menu.addSeparator()
            action = menu.addAction(routine.MODES[mode] + "    " + note)
            action.setCheckable(True)
            action.setChecked(mode == self.mode)
            action.setData(mode)
        return menu

    def _permissions_menu(self):
        menu = self._permission_menu()
        selected = menu.exec_(self.permission_btn.mapToGlobal(C.QPoint(0,-menu.sizeHint().height()-4)))
        mode = selected.data() if selected else None
        menu.deleteLater()
        if mode:
            self.choose_permission(mode)

    def _confirm_full(self):
        dialog = W.QMessageBox(self)
        dialog.setWindowTitle("Maya Codex")
        dialog.setText("允许完全访问？")
        dialog.setInformativeText(
            "此面板将直接执行当前模型生成的 Maya Python 脚本，不再逐次确认。"
            "脚本具有你的本机权限，可以修改或删除文件、访问网络。文件操作无法通过 Maya 撤销。"
            "\n\n此设置适用于面板中的所有对话。")
        remember = W.QCheckBox("记住此选择，下次启动仍允许完全访问")
        dialog.setCheckBox(remember)
        cancel = dialog.addButton("取消", W.QMessageBox.RejectRole)
        allow = dialog.addButton("允许完全访问", W.QMessageBox.AcceptRole)
        dialog.setDefaultButton(cancel)
        dialog.setEscapeButton(cancel)
        dialog.exec_()
        return dialog.clickedButton() == allow, remember.isChecked()

    def choose_permission(self, mode):
        if self._busy or mode not in routine.MODES or mode == self.mode:
            return
        remember = True
        if mode == "full":
            confirmed, remember = self._confirm_full()
            if not confirmed or self._busy:
                return
        warning = ""
        if remember:
            try:
                routine.persist(mode)
            except OSError:
                if mode == "full":
                    self.notify("无法保存权限设置，未开启完全访问。")
                    return
                warning = "权限仅本次生效，未能保存。下次启动仍沿用原设置。"
        self.mode = mode
        self._show_permission()
        self.notify(warning or "已切换至" + routine.MODES[mode] + ("。" if remember else "，仅本次打开面板期间有效。"))

    def notify(self, text):
        self.notice.setText(str(text))
        self.notice.setVisible(bool(text))
        self.notice_timer.start(6000)

    def _history_page(self):
        self._history_items = []
        self._sections = {}
        self._history_buttons = {}
        self._renaming_id = None
        self._history_current = None
        self._deleting_id = None
        page = W.QWidget()
        page.setObjectName("historyPane")
        page.setAttribute(Qt.WA_StyledBackground, True)
        box = _layout(page, (10, 6, 10, 10), 9)
        header = _layout(None, (0,0,0,0), 6, True)
        self.history_back = _Button("history", "收起侧栏")
        self.history_back.clicked.connect(self.close_history)
        header.addWidget(self.history_back)
        self.sidebar_new = W.QPushButton("＋  新建对话")
        self.sidebar_new.setObjectName("sideNew")
        self.sidebar_new.setFixedHeight(30)
        self.sidebar_new.setAutoDefault(False)
        self.sidebar_new.setCursor(Qt.PointingHandCursor)
        self.sidebar_new.clicked.connect(lambda: self.newChat.emit())
        header.addWidget(self.sidebar_new, 1)
        self.history_count = _label("", "hint")
        box.addLayout(header)
        self.history_search = W.QLineEdit()
        self.history_search.setObjectName("historySearch")
        self.history_search.setAccessibleName("搜索历史对话")
        self.history_search.setPlaceholderText("搜索对话")
        self.history_search.returnPressed.connect(self._open_first)
        self.history_search.setClearButtonEnabled(True)
        self.history_search.setFixedHeight(35)
        self.history_search.textChanged.connect(self._filter_history)
        box.addWidget(self.history_search)

        tabs = _layout(None,(0,0,0,0),4,True)
        self.tabs = W.QButtonGroup(page)
        self.recent, self.archived = W.QPushButton("最近"), W.QPushButton("已归档")
        for tab in (self.recent, self.archived):
            tab.setObjectName("historyTab")
            tab.setCheckable(True)
            tab.setCursor(Qt.PointingHandCursor)
            tab.setAutoDefault(False)
            self.tabs.addButton(tab)
            tabs.addWidget(tab)
        self.recent.setChecked(True)
        self.archived.toggled.connect(lambda _: self._filter_history(self.history_search.text()))
        tabs.addStretch()
        tabs.addWidget(self.history_count)
        box.addLayout(tabs)

        self.history_scroll = W.QScrollArea()
        self.history_scroll.setFrameShape(W.QFrame.NoFrame)
        self.history_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.history_scroll.setWidgetResizable(True)
        self.history_scroll.viewport().setAutoFillBackground(False)
        rows = W.QWidget()
        rows.setObjectName("historyRows")
        self.history_rows = _layout(rows, (0, 0, 3, 0), 2)
        self.history_rows.setAlignment(Qt.AlignTop)
        self.history_scroll.setWidget(rows)
        box.addWidget(self.history_scroll, 1)
        self.history_empty = _label("", "empty", True)
        self.history_empty.setWordWrap(True)
        box.addWidget(self.history_empty, 1)
        self.rename_bar = W.QWidget()
        rename = _layout(self.rename_bar, (0,4,0,4), 5, True)
        self.rename_input = W.QLineEdit()
        self.rename_input.setObjectName("historySearch")
        self.rename_input.setMaxLength(80)
        self.rename_input.setAccessibleName("新对话名称")
        self.rename_input.returnPressed.connect(self._rename)
        rename.addWidget(self.rename_input,1)
        for label, slot in (("取消", self._cancel_edit), ("保存", self._rename)):
            button = W.QPushButton(label)
            button.setFixedSize(46, 30)
            button.setObjectName("deny")
            button.clicked.connect(slot)
            rename.addWidget(button)
        self.rename_bar.hide()
        box.addWidget(self.rename_bar)
        self.delete_confirm = W.QWidget()
        confirm = _layout(self.delete_confirm, (0,4,0,4), 8)
        self.delete_title = _label("")
        self.delete_title.setWordWrap(True)
        self.delete_title.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Preferred)
        confirm.addWidget(self.delete_title)
        actions = _layout(None, (0,0,0,0), 8, True)
        for text, name, slot in [("取消", "deny", self._cancel_edit),
                                 ("删除记录", "confirmDelete", self._confirm_delete)]:
            btn = W.QPushButton(text)
            btn.setObjectName(name)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setAutoDefault(False)
            btn.setFixedHeight(32)
            btn.clicked.connect(slot)
            actions.addWidget(btn)
        confirm.addLayout(actions)
        self.delete_confirm.hide()
        box.addWidget(self.delete_confirm)
        self.history_count.setToolTip("聊天文字保存在本机，不保存视口截图。")
        return page

    def _page_changed(self, *_):
        self.entry.setVisible(not self._pending)

    def history_visible(self):
        return self._sidebar

    def _dock_history(self, visible):
        self._sidebar = visible
        extra = self.history_page.minimumWidth() + self.splitter.handleWidth() if visible else 0
        self.setMinimumWidth(self.body.minimumWidth() + extra)
        self.splitter.set_expanded(visible)
        if visible and self.isVisible():
            self.fit_timer.start(0)
        self.history_btn.setChecked(visible)
        self.history_btn.setVisible(not visible)
        self.new_btn.setVisible(not visible)
        self.updateGeometry()
        self._status_fit()

    def showEvent(self, event):
        super().showEvent(event)
        if self._sidebar:
            self.fit_timer.start(0)

    def _fit_history_dock(self):
        # Maya can restore the right dock narrower than its requested initialWidth.
        # Only on opening, borrow room from the adjacent viewport if necessary.
        if not self._sidebar or not self.isVisible():
            return
        needed = self.splitter.preferred_width + self.splitter.handleWidth() + self.body.minimumWidth()
        if self.width() >= needed:
            return
        tab = self.parentWidget()
        while tab and not isinstance(tab, W.QTabWidget):
            tab = tab.parentWidget()
        if not tab or tab.count() != 1:
            return
        outer = tab.parentWidget()
        if not isinstance(outer, W.QSplitter) or outer.orientation() != Qt.Horizontal:
            return
        i = outer.indexOf(tab)
        if i < 1 or i != outer.count()-1:
            return
        sizes = outer.sizes()
        reserve = max(outer.width()//3, outer.widget(i-1).minimumWidth())
        gain = min(sizes[i-1]-reserve, needed-self.width()+64)
        if gain > 0:
            sizes[i-1] -= gain
            sizes[i] += gain
            outer.setSizes(sizes)

    def _toggle_history(self):
        if self._sidebar:
            self.close_history()
        elif not self._busy:
            self.history_btn.setChecked(False)
            self.historyRequested.emit()

    def close_history(self):
        self._cancel_edit()
        self._dock_history(False)
        self.editor.setFocus()

    def _search_chats(self):
        if self._busy:
            return
        if not self.history_visible():
            self.historyRequested.emit()
        self.history_search.setFocus()
        self.history_search.selectAll()

    def _history_escape(self):
        if self._renaming_id or self._deleting_id:
            self._cancel_edit()
            self.history_search.setFocus()
        elif self.history_search.text():
            self.history_search.clear()
        else:
            self.close_history()

    def _open_first(self):
        for _, row in self._history_items:
            if not row.isHidden():
                self._select_chat(row.property("chatId"))
                return

    @staticmethod
    def _section_name(item):
        if item.get("pinned"):
            return "已置顶"
        date = C.QDate.fromString(item["updated"][:10], "yyyy-MM-dd")
        if not date.isValid():
            return "更早"
        days = date.daysTo(C.QDate.currentDate())
        return ("今天" if days <= 0 else "昨天" if days == 1 else
                "过去 7 天" if days < 7 else "过去 30 天" if days < 30 else "更早")

    def _row_menu(self, item):
        menu = W.QMenu(self)
        menu.setStyleSheet(_MENU)
        if not item.get("archived"):
            menu.addAction("取消置顶" if item.get("pinned") else "置顶").setData("pinned")
        menu.addAction("重命名").setData("title")
        menu.addAction("取消归档" if item.get("archived") else "归档").setData("archived")
        menu.addSeparator()
        menu.addAction("删除对话…").setData("delete")
        return menu

    def _more(self, item, position):
        menu = self._row_menu(item)
        action = menu.exec_(position)
        field = action.data() if action else None
        menu.deleteLater()
        if field:
            self._history_action(item, field)

    def _history_action(self, item, field):
        self._cancel_edit()
        key = item["id"]
        if field == "delete":
            self._ask_delete(key, item["title"])
        elif field == "title":
            self._renaming_id = key
            self.rename_input.setText(item["title"])
            self.rename_bar.show()
            self.rename_input.setFocus()
            self.rename_input.selectAll()
        elif field in ("pinned", "archived"):
            self.chatEdited.emit(key, field, not item.get(field, False))

    def _rename(self):
        key, title = self._renaming_id, self.rename_input.text().strip()
        if key and title:
            self._cancel_edit()
            self.chatEdited.emit(key, "title", title)

    def show_history(self, items, current_id=None):
        if self._busy:
            return
        focus = W.QApplication.focusWidget()
        keep_focus = focus is None or not self.history_page.isAncestorOf(focus)
        if not self.history_visible():
            self.history_search.clear()
            self.recent.setChecked(True)
        self._cancel_edit()
        self._history_current = current_id
        self._history_items.clear()
        self._history_buttons.clear()
        self._sections.clear()
        while self.history_rows.count():
            row = self.history_rows.takeAt(0).widget()
            row.hide()
            row.deleteLater()
        for item in sorted(items, key=lambda r: not r.get("pinned", False)):
            key = item["id"]
            section = self._section_name(item)
            if section not in self._sections:
                title = _label(section, "section")
                title.setFixedHeight(28)
                self._sections[section] = title
                self.history_rows.addWidget(title)
            row = W.QFrame()
            row.setObjectName("historyRow")
            row.setProperty("current", key == current_id)
            row.setProperty("chatId", key)
            row.setProperty("archived", bool(item.get("archived")))
            row.setProperty("section", section)
            row.setFixedHeight(36)
            layout = _layout(row, (0,0,6,0), 3, True)
            btn = _HistoryOpen(item, key == current_id)
            btn.clicked.connect(lambda checked=False, k=key: self._select_chat(k))
            layout.addWidget(btn, 1)
            self._history_buttons[key] = btn
            more = _HistoryMore(item["updated"])
            more.clicked.connect(lambda checked=False, i=item, b=more:
                                 self._more(i, b.mapToGlobal(C.QPoint(0,b.height()))))
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(
                lambda pos, i=item, b=btn: self._more(i, b.mapToGlobal(pos)))
            layout.addWidget(more)
            self.history_rows.addWidget(row)
            search = (btn.title + " " + (item.get("model") or "")).casefold()
            self._history_items.append((search, row))
        if not self._sidebar:
            self._dock_history(True)
        self._filter_history(self.history_search.text())
        if not keep_focus:
            self.history_search.setFocus()

    def _filter_history(self, query):
        self._cancel_edit()
        key = query.strip().casefold()
        total = 0
        visible_groups = set()
        for text, row in self._history_items:
            btn = self._history_buttons[row.property("chatId")]
            visible = row.property("archived") == self.archived.isChecked()
            btn.detail = ""
            if visible and key not in text:
                pos = btn.body.casefold().find(key)
                visible = pos >= 0
                if visible:
                    snippet = btn.body[max(0,pos-10):pos+65]
                    btn.detail = ("…" if pos > 10 else "") + " ".join(snippet.split())
            row.setFixedHeight(52 if btn.detail else 36)
            row.setVisible(visible)
            if visible:
                visible_groups.add(row.property("section"))
                btn.update()
                total += 1
        for name, heading in self._sections.items():
            heading.setVisible(name in visible_groups)
        self.history_count.setText("%d 个对话" % total)
        self.history_scroll.setVisible(bool(total))
        self.history_empty.setVisible(not total)
        self.history_empty.setText("没有匹配的对话" if key else
                                   "暂无已归档的对话" if self.archived.isChecked() else
                                   "还没有历史对话\n发送第一条消息后会自动保存。")
        self.history_scroll.verticalScrollBar().setValue(0)

    def _select_chat(self, key):
        if not self._busy:
            if key == self._history_current:
                self.editor.setFocus()
            else:
                self.chatSelected.emit(key)

    def _ask_delete(self, key, title):
        self._deleting_id = key
        shortened = self.fontMetrics().elidedText(title, Qt.ElideRight, max(100, self.history_page.width()-50))
        self.delete_title.setText("删除这条本地记录？此操作无法撤销。\n「%s」" % shortened)
        self.delete_confirm.show()

    def _cancel_edit(self):
        self._renaming_id = None
        self.rename_bar.hide()
        self._deleting_id = None
        self.delete_confirm.hide()

    def _confirm_delete(self):
        key = self._deleting_id
        self._cancel_edit()
        if key and not self._busy:
            self.chatDeleted.emit(key)

    def _intro(self):
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(W.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        body = W.QWidget()
        body.setObjectName("intro")
        stack = _layout(body, (14,14,14,14), 0)
        stack.addStretch(3)
        stack.addWidget(_Cube(), 0, Qt.AlignHCenter)
        stack.addSpacing(7)
        stack.addWidget(_label("想在 Maya 里做什么？", "title", True))
        stack.addSpacing(24)
        for icon, label, prompt, view in [
            ("tree", "梳理场景结构", "请概括当前场景的层级和对象类型，指出值得整理的地方。只检查，不修改。", False),
            ("focus", "检查选中的模型", "请检查当前选中模型的拓扑和法线问题，只报告发现，不修改模型。", False),
            ("view", "分析视口构图", "请根据这张视口截图分析构图，并给出具体的调整建议。", True),
        ]:
            btn = _Button(icon, label, prompt)
            btn.clicked.connect(lambda checked=False, t=prompt, pic=view: self._suggest(t, pic))
            stack.addWidget(btn)
            stack.addSpacing(8)
        stack.addSpacing(8)
        self.privacy = _label("", "hint", True)
        self.privacy.setToolTip("场景名称、对象名和当前选择等信息可能发送给当前服务商。仅在选择相机按钮时附加截图。")
        stack.addWidget(self.privacy)
        stack.addStretch(4)
        scroll.setWidget(body)
        body.setAutoFillBackground(False)
        return scroll

    def _review(self):
        page = W.QWidget()
        box = _layout(page, (13,13,13,13), 9)
        box.addWidget(_label("需要你的确认", "title"))
        self.action = _label("")
        self.action.setWordWrap(True)
        self.action.setMaximumHeight(58)
        box.addWidget(self.action)
        self.script = W.QPlainTextEdit()
        self.script.setObjectName("script")
        self.script.setReadOnly(True)
        self.script.setTabStopDistance(31)
        self.script.setWordWrapMode(G.QTextOption.WrapAtWordBoundaryOrAnywhere)
        box.addWidget(self.script, 1)
        box.addWidget(_label("脚本有本机权限。请核对代码后再允许。", "hint"))
        buttons = _layout(None, (0,0,0,0), 8, True)
        for text, name, result in [("拒绝", "deny", False), ("允许一次", "accept", True)]:
            b = W.QPushButton(text)
            b.setObjectName(name)
            b.setAutoDefault(False)
            b.setFixedHeight(33)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda checked=False, choice=result: self._decide(choice))
            buttons.addWidget(b)
        box.addLayout(buttons)
        return page

    def sizeHint(self):
        return C.QSize(620 if self._sidebar else 360, 620)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._status_fit()

    def _status_fit(self, *_):
        if hasattr(self, "status"):
            self.status.setText(self.status.fontMetrics().elidedText(
                self._status_text, Qt.ElideRight, max(62, self.width()-(self.history_page.width()+self.splitter.handleWidth()+110 if self._sidebar else 178))))

    def set_status(self, text, ok):
        self._status_text = str(text)
        self.status.setToolTip(self._status_text)
        self.dot.setText("●" if ok else "○")
        self.dot.setStyleSheet("color:%s; font-size:11px;" % (ACCENT if ok else "#bbbbbb"))
        self._status_fit()

    def set_efforts(self, options, selected):
        self.effort_options = options
        self.effort_selected = selected
        label = options.get(selected, "默认")
        button = self.effort_btn
        button.setVisible(bool(options))
        button.setEnabled(not self._busy and bool(options))
        button.setText(button.fontMetrics().elidedText(label, Qt.ElideRight, 60))
        button.setFixedWidth(max(64, button.fontMetrics().horizontalAdvance(button.text()) + 46))
        button.setToolTip("推理等级")
        button.setAccessibleName("推理等级，当前" + label)

    def _effort_menu(self):
        menu = W.QMenu(self)
        menu.setStyleSheet(_MENU)
        menu.setMinimumWidth(102)
        for key, name in self.effort_options.items():
            action = menu.addAction(name.replace("&", "&&"))
            action.setCheckable(True)
            action.setChecked(key == self.effort_selected)
            action.setData(key)
        return menu

    def _choose_effort(self):
        if self._busy or not self.effort_options:
            return
        menu = self._effort_menu()
        btn = self.effort_btn
        size = menu.sizeHint()
        x = max(-btn.mapTo(self, C.QPoint()).x()+7, btn.width()-size.width())
        action = menu.exec_(btn.mapToGlobal(C.QPoint(x, -size.height()-4)))
        if action and not self._busy:
            self.effortChanged.emit(action.data())
        menu.deleteLater()

    def set_models(self, models, selected):
        self.models.clear()
        for name in dict.fromkeys(([selected] if selected else []) + list(models)):
            self.models.addItem(name, name)
        if not self.models.count():
            self.models.addItem("默认模型", "")
        self.models.setToolTip(self.models.currentText())
        self.models.setMaximumWidth(self.models.fontMetrics().horizontalAdvance(self.models.currentText()) + 36)
        self._sync()

    def _select(self, index):
        self.models.setToolTip(self.models.currentText())
        self.models.setMaximumWidth(self.models.fontMetrics().horizontalAdvance(self.models.currentText()) + 36)
        self.modelChanged.emit(self.models.itemData(index) or "")

    def _suggest(self, prompt, attach):
        if self._busy:
            return
        self.editor.setPlainText(prompt)
        self.editor.moveCursor(G.QTextCursor.End)
        self.camera.setChecked(attach)
        self.editor.setFocus()

    def _focus(self, active):
        self.card.setProperty("active", active)
        self.card.style().unpolish(self.card)
        self.card.style().polish(self.card)
        self.card.update()

    def _sync(self):
        self.send.setEnabled(self._busy or bool(self.editor.toPlainText().strip()))
        self.models.setEnabled(not self._busy and self.models.count() > 1)
        self.effort_btn.setEnabled(not self._busy and bool(self.effort_options))
        for button in (self.account, self.new_btn, self.history_btn, self.permission_btn):
            button.setEnabled(not self._busy)

    def set_busy(self, busy):
        self._busy = bool(busy)
        self.history_page.setEnabled(not self._busy)
        self.send.glyph = "stop" if busy else "send"
        title = "停止生成" if busy else "发送消息"
        self.send.setAccessibleName(title)
        self.send.setToolTip(title)
        self.send.update()
        self._sync()

    def _submit(self):
        if self._busy:
            if self.sender() is self.send:
                self.stopped.emit()
            return
        text = self.editor.toPlainText().strip()
        if text:
            image = self.camera.isChecked()
            self.editor.clear()
            self.camera.setChecked(False)
            self.submitted.emit(text, image)

    def _write(self, text, color, size, space=None, strong=False):
        # Keep untrusted text literal. Never load model-generated HTML or URLs.
        if not self._pending:
            self.pages.setCurrentWidget(self.chat)
        bar = self.chat.verticalScrollBar()
        follow = bar.maximum()-bar.value() < 25
        cur = G.QTextCursor(self.chat.document())
        cur.movePosition(G.QTextCursor.End)
        if space is not None:
            block = G.QTextBlockFormat()
            block.setLineHeight(125, G.QTextBlockFormat.ProportionalHeight)
            if cur.position():
                block.setTopMargin(space)
                cur.insertBlock(block)
            else:
                cur.setBlockFormat(block)
        fmt = G.QTextCharFormat()
        font = G.QFont(FONT)
        font.setPixelSize(size)
        font.setBold(strong)
        fmt.setFont(font)
        fmt.setForeground(G.QColor(color))
        cur.insertText(text, fmt)
        if follow:
            bar.setValue(bar.maximum())

    def append_user(self, text, has_image=False):
        self._streaming = False
        self._write("你   ·   已附视口截图" if has_image else "你", MUTED, 12, 18, True)
        self._write(text, INK, 14, 4)
        self.chat.verticalScrollBar().setValue(self.chat.verticalScrollBar().maximum())

    def append_delta(self, text, source=None):
        if not text:
            return
        if not self._streaming:
            label = source if source is not None else self.provider_label(self.provider)
            self._write(label, ACCENT, 12, 18, True)
        self._write(text, INK, 14, None if self._streaming else 4)
        self._streaming = True

    def note(self, text):
        if text:
            self._streaming = False
            self._write(text, MUTED, 12, 12)

    def ask(self, approval_id, title, details):
        self._pending.append((str(approval_id), str(title), str(details)))
        if len(self._pending) == 1:
            self._show_review()

    def _show_review(self):
        if self._pending:
            _, title, details = self._pending[0]
            self.action.setText(title)
            self.action.setToolTip(title)
            self.script.setPlainText(details)
            self.script.moveCursor(G.QTextCursor.Start)
            self.entry.hide()
            self.pages.setCurrentWidget(self.review)
            self.script.setFocus()
        else:
            self.script.clear()
            self.entry.show()
            self.pages.setCurrentWidget(self.intro if self.chat.document().isEmpty() else self.chat)

    def _decide(self, allow):
        if not self._pending:
            return
        identifier, _, _ = self._pending.pop(0)
        self._show_review()
        self.decision.emit(identifier, allow)

    def finish(self):
        self._streaming = False
        self._pending.clear()
        self._show_review()
        self.set_busy(False)

    def clear_chat(self):
        self.chat.clear()
        self.editor.clear()
        self.camera.setChecked(False)
        self.finish()
