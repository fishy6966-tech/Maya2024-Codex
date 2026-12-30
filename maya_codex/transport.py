"""Windows stdio transport for Codex App Server, independent of the RPC layer."""

import ctypes as C
from ctypes import wintypes as W
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import threading

from PySide2 import QtCore


_ROOT = Path(__file__).resolve().parents[1]
_KERNEL = C.WinDLL("kernel32", use_last_error=True)


def _installed_cli():
    # Ask Windows for the package registered to this user, even if Maya inherited
    # an old PATH, WindowsApps is not enumerable or the app has just updated.
    family = "OpenAI.Codex_2p2nqsd0c76g0"
    n, length = W.DWORD(), W.DWORD()
    lookup = _KERNEL.GetPackagesByPackageFamily
    if lookup(family, C.byref(n), None, C.byref(length), None) != 122:
        return
    names = (C.c_wchar_p * n.value)()
    buf = C.create_unicode_buffer(length.value)
    if lookup(family, C.byref(n), names, C.byref(length), buf):
        return
    for name in names:
        size = W.DWORD(32768)
        path = C.create_unicode_buffer(size.value)
        if name and not _KERNEL.GetPackagePathByFullName(name, C.byref(size), path):
            yield Path(path.value) / "app" / "resources" / "codex.exe"


def resolve_exe():
    """Return an absolute path. Never resolve an executable from the scene cwd."""
    override = os.environ.get("MAYA_CODEX_EXE")
    if override:
        exe = Path(override.strip('"'))
        if exe.is_absolute() and exe.is_file() and exe.suffix.lower() == ".exe":
            return str(exe)
        raise FileNotFoundError("请检查 MAYA_CODEX_EXE 指向的可执行文件。")
    for exe in _installed_cli():
        if exe.is_file():
            return str(exe)
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        exe = Path(entry.strip('"')) / "codex.exe"
        if exe.is_absolute() and exe.is_file():
            return str(exe)
    raise FileNotFoundError("未找到 Codex。请安装 Codex 或设置 MAYA_CODEX_EXE。")


def _environment(exe):
    env = os.environ.copy()
    for name in list(env):
        if name in ("OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY",
                    "ANTHROPIC_API_KEY", "DEEPSEEK_API_KEY") or name.startswith(
                        ("PYTHON", "QT_", "PYSIDE", "QML", "MAYA_")):
            del env[name]
    env["PATH"] = str(Path(exe).parent) + os.pathsep + env.get("PATH", "")
    return env


# JOBOBJECT_EXTENDED_LIMIT_INFORMATION. A non-inheritable private Job handle
# ties both Codex and its child processes to this specific panel's lifetime.
class _JobLimits(C.Structure):
    _fields_ = [
        ("times", C.c_int64 * 2),
        ("flags", W.DWORD),
        ("working_set", C.c_size_t * 2),
        ("process_limit", W.DWORD),
        ("affinity", C.c_size_t),
        ("priority", W.DWORD),
        ("scheduling", W.DWORD),
        ("io_counters", C.c_uint64 * 6),
        ("memory", C.c_size_t * 4),
    ]


_KERNEL.CreateJobObjectW.restype = W.HANDLE
_KERNEL.CreateJobObjectW.argtypes = (C.c_void_p, W.LPCWSTR)
_KERNEL.SetInformationJobObject.argtypes = (W.HANDLE, C.c_int, C.c_void_p, W.DWORD)
_KERNEL.AssignProcessToJobObject.argtypes = (W.HANDLE, W.HANDLE)
_KERNEL.CloseHandle.argtypes = (W.HANDLE,)


def _create_job():
    job = _KERNEL.CreateJobObjectW(None, None)
    if not job:
        raise C.WinError(C.get_last_error())
    limits = _JobLimits()
    limits.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    if not _KERNEL.SetInformationJobObject(job, 9, C.byref(limits), C.sizeof(limits)):
        code = C.get_last_error()
        _KERNEL.CloseHandle(job)
        raise C.WinError(code)
    return job


class _Session:
    """One lifetime. Only the supervisor owns the job and waits for processes."""

    def __init__(self, owner, args):
        self.owner = owner
        self.args = args
        self.outgoing = Queue()
        self.stopped = threading.Event()
        self._lock = threading.Lock()

    def close(self, error=None):
        with self._lock:
            if self.stopped.is_set():
                return
            self.stopped.set()
            self.outgoing.put(None)
        if error:
            try:
                self.owner.failed.emit(error)
            except RuntimeError:  # Maya already destroyed the Qt parent
                pass

    def run(self):
        proc = job = None
        try:
            exe = resolve_exe()
            if self.stopped.is_set():
                return
            job = _create_job()
            proc = subprocess.Popen(
                [exe, "app-server", *self.args],
                cwd=str(_ROOT), env=_environment(exe),
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                bufsize=0, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            # No requests are written until the entire process tree is supervised.
            if not _KERNEL.AssignProcessToJobObject(job, int(proc._handle)):
                raise C.WinError(C.get_last_error())
            for fn, pipe in ((self._receive, proc.stdout), (self._write, proc.stdin)):
                threading.Thread(target=fn, args=(pipe,), daemon=True).start()
            self.stopped.wait()
        except FileNotFoundError:
            self.close("未找到 Codex，请检查安装路径或 MAYA_CODEX_EXE 设置。")
        except Exception as error:
            code = getattr(error, "winerror", None) or type(error).__name__
            self.close("无法启动 Codex（%s）。请检查安装并重试。" % code)
        finally:
            if job:
                _KERNEL.CloseHandle(job)
            if proc is not None:
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                proc.stdin.close()
                proc.stdout.close()

    def _receive(self, pipe):
        try:
            buf = bytearray()
            while not self.stopped.is_set():
                data = pipe.read(65536)
                if not data:
                    break
                buf.extend(data)
                while b"\n" in buf and not self.stopped.is_set():
                    pos = buf.index(b"\n")
                    line = buf[:pos]
                    del buf[:pos+1]
                    if not line.strip():
                        continue
                    message = json.loads(line)
                    if isinstance(message, dict):
                        self.owner.received.emit(message)
        except (OSError, RuntimeError, ValueError):
            pass
        finally:
            self.close("Codex 连接已断开，请重新连接。")

    def _write(self, pipe):
        try:
            while not self.stopped.is_set():
                obj = self.outgoing.get()
                if obj is None:
                    return
                chunk = memoryview((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))
                while chunk and not self.stopped.is_set():
                    sent = pipe.write(chunk)
                    if not sent:
                        raise BrokenPipeError()
                    chunk = chunk[sent:]
        except (OSError, ValueError, TypeError):
            self.close("无法向 Codex 发送请求，请重新连接。")


class Transport(QtCore.QObject):
    """Use from Maya's UI thread. start, send and close never wait on the CLI."""

    received = QtCore.Signal(object)
    failed = QtCore.Signal(str)

    def __init__(self, parent=None, args=()):
        super().__init__(parent)
        self._args = tuple(args)
        self._session = None
        app = QtCore.QCoreApplication.instance()
        if app is not None:
            app.aboutToQuit.connect(self.close)
        self.destroyed.connect(lambda *_: self.close())

    def start(self):
        if self._session is not None and not self._session.stopped.is_set():
            return
        self._session = _Session(self, self._args)
        threading.Thread(target=self._session.run, name="MayaCodexIO", daemon=True).start()

    def send(self, message):
        if self._session is None or self._session.stopped.is_set():
            self.failed.emit("Codex 尚未连接。")
            return
        self._session.outgoing.put(message)

    @QtCore.Slot()
    def close(self):
        if self._session is not None:
            self._session.close()
            self._session = None
