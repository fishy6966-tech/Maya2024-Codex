"""Standalone mayapy smoke test. Does not send a model prompt or touch a scene."""
from pathlib import Path
import os
import sys
import time
from PySide2 import QtCore

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from maya_codex.transport import Transport, resolve_exe


class Smoke(QtCore.QObject):
    def __init__(self):
        super().__init__()
        self.connection = Transport(self)
        self.connection.received.connect(self.received)
        self.connection.failed.connect(self.fail)
        self.session = None
        self.checks = set()

    @QtCore.Slot(str)
    def fail(self, err):
        print("Failure:",err)
        app.exit(1)

    def send(self, num, method, params):
        request = {"jsonrpc":"2.0","method":method,"params":params}
        if num is not None:
            request["id"] = num
        self.connection.send(request)

    def start(self):
        self.connection.start()
        self.send(1,"initialize",{"clientInfo":{"name":"maya_codex_smoke","version":"1.0"}})

    @QtCore.Slot(object)
    def received(self, msg):
        assert QtCore.QThread.currentThread() == app.thread()
        num = msg.get("id")
        if num is None:
            return
        if msg.get('error'):
            return self.fail('Failed request %s' % num)
        print("Received", num, flush=True)
        self.checks.add(num)
        if num == 1:
            self.send(None, "initialized", {})
            self.send(2, "account/read", {"refreshToken":False})
            self.send(3, "model/list", {"limit":100})
        elif num == 2:
            account = msg["result"]["account"] or {}
            print("account type", account.get("type"))
        elif num == 3:
            print("model count",len(msg["result"]["data"]))
        if self.checks == {1,2,3}:
            t = time.monotonic()
            self.connection.close()
            self.connection.close()
            print("Close took %.2f ms" % ((time.monotonic()-t)*1000))
            QtCore.QTimer.singleShot(1000, app.quit)


if __name__=="__main__":
    app = QtCore.QCoreApplication(sys.argv)
    before = os.environ["PATH"]
    os.environ["PATH"] = os.environ["SystemRoot"]
    print("Without PATH",Path(resolve_exe()).name)
    os.environ["PATH"] = before
    smoke = Smoke()
    QtCore.QTimer.singleShot(0,smoke.start)
    QtCore.QTimer.singleShot(30000,lambda:smoke.fail('Timeout'))
    sys.exit(app.exec_())
