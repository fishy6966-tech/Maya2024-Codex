"""One narrow Maya child widget. The dock is completely out of layout when folded."""
from PySide2 import QtCore as C, QtGui as G, QtWidgets as W
import shiboken2

Qt = C.Qt


def valid(obj):
    return obj is not None and shiboken2.isValid(obj)


def tab_for(panel):
    if not valid(panel):
        return None
    obj = panel.parentWidget()
    while obj:
        if isinstance(obj, W.QTabWidget):
            return obj
        obj = obj.parentWidget()


class Edge(W.QAbstractButton):
    def __init__(self, parent, dock):
        super().__init__(parent)
        self.dock = dock
        self.host = parent
        self.setObjectName("MayaCodexToggle")
        self.setFixedSize(24, 54)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)
        self.setAttribute(Qt.WA_Hover)
        self.setAccessibleName("展开或收起 Codex AI")
        self.clicked.connect(self.toggle_panel)
        self.ending = False
        self.used = False
        self.folded = None
        self.target = None
        self.overlay = W.QLabel(parent)
        self.overlay.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.overlay.setStyleSheet("background: #444444; padding:0; border:0;")
        self.overlay.setScaledContents(True)
        self.overlay.hide()
        self.motion = C.QVariantAnimation(self)
        self.motion.setDuration(200)
        self.motion.setEasingCurve(C.QEasingCurve.OutCubic)
        self.motion.valueChanged.connect(self.frame)
        self.motion.finished.connect(self.complete)
        self.timer = C.QTimer(self)
        self.timer.timeout.connect(self.sync)
        self.timer.start(260)
        self.startup = C.QTimer(self)
        self.startup.setSingleShot(True)
        self.startup.timeout.connect(self.initial_fold)
        self.startup.start(200)
        self.expanded = False
        self.activity = ""
        self.tip = ""
        self.sync()
        self.show()
        self.raise_()

    def initial_fold(self):
        # Maya restores the workspace behind the modal Welcome window.
        # isVisible() becomes reliable only after the actual work area opens.
        if self.ending or self.used:
            return
        if not self.host.isVisible():
            self.startup.start(300)
            return
        panel = self.dock.PANEL
        if valid(panel) and panel.isVisible() and not panel.controller.busy:
            tab = tab_for(panel)
            if valid(tab) and tab.count() == 1 and tab.window() == self.host:
                self.full = C.QRect(tab.mapTo(self.host, C.QPoint()), tab.size())
                self.folded = tab
                tab.hide()
                self.sync()

    def shutdown(self):
        self.ending = True
        self.startup.stop()
        self.timer.stop()
        self.motion.stop()
        self.target = None

    def dispose(self):
        self.shutdown()
        if valid(self.folded):
            self.folded.show()
        self.overlay.hide()
        self.overlay.deleteLater()
        self.hide()
        self.deleteLater()

    def sync(self):
        if self.ending or self.target is not None or not valid(self.host):
            return
        panel = self.dock.PANEL
        self.expanded = valid(panel) and panel.isVisible()
        boundary = self.host.width()
        if self.expanded and panel.window() == self.host:
            p = panel.mapTo(self.host, C.QPoint())
            if p.x() > self.host.width() // 2:
                boundary = p.x() - 2
        self.move(max(0, boundary - self.width()), max(0, (self.host.height()-self.height())//2))
        agent = getattr(panel, "controller", None) if valid(panel) else None
        self.activity = ("等待确认" if agent and agent.approvals else
                         "正在生成" if agent and agent.busy else "")
        tip = ("收起 Codex AI  ›" if self.expanded else "‹  展开 Codex AI")
        if self.activity:
            tip += " · " + self.activity
        if self.tip != tip:
            self.setToolTip(tip)
            self.tip = tip
            self.update()
        if self.host.isVisible() and not self.isVisible():
            self.show()
        if self.isVisible() and self.host.childAt(self.geometry().center()) is not self:
            self.raise_()

    def paintEvent(self, event):
        # Native-style tab, conversation bubble and direction marker. The
        # three activity dots and approval mark also work without colour.
        p = G.QPainter(self)
        p.setRenderHint(G.QPainter.Antialiasing)
        p.setPen(G.QPen(G.QColor("#252525"), 1))
        background = "#383838" if self.isDown() else "#696969" if self.underMouse() else "#515151"
        p.setBrush(G.QColor(background))
        p.drawRoundedRect(C.QRectF(.5, .5, self.width()+3, self.height()-1), 3, 3)
        p.setPen(G.QPen(G.QColor("#777777" if not self.isDown() else "#444444"), 1))
        p.drawLine(C.QPointF(3,1.5), C.QPointF(self.width(),1.5))
        icon = G.QColor("#ffffff" if self.underMouse() or self.activity else "#dedede")
        p.translate(self.width()/2, self.height()/2)
        p.setPen(G.QPen(icon, 1.35, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        shape = G.QPainterPath()
        shape.moveTo(-6.5,-15.5)
        for x,y in [(6.5,-15.5),(6.5,-6.5),(-.5,-6.5),(-4,-3.5),(-4,-6.5),(-6.5,-6.5)]:
            shape.lineTo(x,y)
        shape.closeSubpath()
        p.drawPath(shape)
        if self.activity == "等待确认":
            p.drawLine(C.QPointF(0,-13.5), C.QPointF(0,-10.5))
            p.drawPoint(C.QPointF(0,-8.5))
        elif self.activity:
            for x in (-3.25,0,3.25):
                p.drawPoint(C.QPointF(x,-11))
        else:
            p.setPen(G.QPen(icon, 1))
            p.drawLine(C.QPointF(-4,-12.5), C.QPointF(4,-12.5))
            p.drawLine(C.QPointF(-4,-9.5), C.QPointF(1,-9.5))
        p.setPen(Qt.NoPen)
        p.setBrush(icon)
        sign = 1 if self.expanded else -1
        p.drawPolygon(G.QPolygonF([C.QPointF(-3*sign,6),C.QPointF(3.5*sign,11),
                                   C.QPointF(-3*sign,16)]))
        p.end()

    def toggle_panel(self, *_):
        self.used = True
        if self.target is None:
            self.slide(not (valid(self.dock.PANEL) and self.dock.PANEL.isVisible()))
        else:
            self.slide(not self.target)

    def slide(self, expand):
        if self.ending:
            return
        if self.target is not None:
            if expand == self.target:
                return
            self.motion.stop()
            start = self.overlay.x()
        else:
            panel = self.dock.PANEL
            if not valid(panel):
                if not expand:
                    return
                panel = self.dock.show()
                tab = tab_for(panel)
                if not valid(tab) or tab.count() != 1 or tab.window() != self.host:
                    self.sync()
                    return
                # On a new workspace create the content just once, then slide it in.
                self.full = C.QRect(tab.mapTo(self.host,C.QPoint()),tab.size())
                self.folded = tab
                tab.hide()
            if expand == panel.isVisible():
                return
            tab = tab_for(panel)
            if (not valid(tab) or tab.count() != 1 or tab.window() != self.host or
                    (expand and self.folded != tab)):
                if expand:
                    self.dock.show()
                elif valid(tab) and tab.count() > 1:
                    tab.setCurrentIndex((tab.currentIndex()+1) % tab.count())
                elif panel.window() != self.host:
                    panel.window().hide()
                self.sync()
                return
            if not expand:
                self.full = C.QRect(tab.mapTo(self.host,C.QPoint()),tab.size())
                self.folded = tab
            if not hasattr(self,'full'):
                self.dock.show()
                return
            # A hidden QSplitter child in Maya can have zero width.
            width = max(self.full.width(), panel.width()+4, panel.minimumWidth()+4)
            self.full.setWidth(min(width, self.host.width()-self.width()))
            self.full.moveRight(self.host.width()-1)
            self.full.setBottom(self.host.height()-1)
            # A transient pixmap avoids resizing Maya's 3D viewport every frame.
            preview = self.preview(panel) if expand else tab.grab()
            self.overlay.setPixmap(preview)
            self.overlay.setGeometry(self.full)
            start = self.host.width() if expand else self.full.left()
            self.overlay.move(start, self.full.top())
            self.overlay.show()
            self.overlay.raise_()
            self.raise_()
            if not expand:
                tab.hide()
        self.target = expand
        self.expanded = expand
        self.motion.setStartValue(start)
        self.motion.setEndValue(self.full.left() if expand else self.host.width())
        self.motion.start()
        self.update()

    def preview(self, panel):
        # Grab the live child. Unlike the folded parent it retains usable geometry.
        body = panel.grab()
        w, h = self.full.width(), self.full.height()
        scale = panel.devicePixelRatioF()
        preview = G.QPixmap(max(1,round(w*scale)),max(1,round(h*scale)))
        preview.setDevicePixelRatio(scale)
        preview.fill(G.QColor("#383838"))
        painter = G.QPainter(preview)
        painter.setPen(G.QColor("#ebebeb"))
        painter.drawText(C.QRect(7,0,w-14,21),Qt.AlignLeft | Qt.AlignVCenter,"Codex AI")
        painter.drawPixmap(C.QRect(2,21,w-4,h-23),body)
        painter.end()
        return preview

    def frame(self, x):
        if self.target is None:
            return
        self.overlay.move(int(x), self.full.top())
        self.move(int(x)-self.width(), self.y())

    def complete(self):
        expand = self.target
        self.target = None
        if expand:
            self.reveal()
        self.overlay.hide()
        self.overlay.clear()
        self.sync()


    def reveal(self):
        if self.target is not None:
            self.motion.stop()
            self.target = None
            self.overlay.hide()
            self.overlay.clear()
        if valid(self.folded):
            self.folded.show()
        self.folded = None
        panel = self.dock.PANEL
        if valid(panel):
            if panel.window() != self.host and panel.window().isHidden() and panel.window() is not panel.parentWidget():
                panel.window().show()
            tab = tab_for(panel)
            if valid(tab) and tab.count() > 1:
                for index in range(tab.count()):
                    page = tab.widget(index)
                    if page and (page is panel or page.isAncestorOf(panel)):
                        tab.setCurrentIndex(index)
                        break
            if not panel.controller.approvals:
                panel.editor.setFocus()
