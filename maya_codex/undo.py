"""Undo only contiguous, individually identified chunks from one response."""
import uuid


class TurnUndo:
    def __init__(self, cmds):
        self.cmds = cmds
        self.names = []
        self.blocked = False

    def clear(self):
        self.names.clear()
        self.blocked = False

    def _head(self):
        if not self.cmds.undoInfo(query=True, state=True):
            return None
        if self.cmds.undoInfo(query=True, undoQueueEmpty=True):
            return ""
        return self.cmds.undoInfo(query=True, undoName=True)

    def _read(self):
        try:
            return self._head()
        except Exception:
            # Tracking failures must never retry an operation.
            return None

    def available(self):
        if self.names and self._read() != self.names[-1]:
            self.blocked = True
        return bool(self.names) and not self.blocked

    def perform(self, operation, *args):
        # Each call is synchronous. No open chunk spans an RPC wait or user input.
        if self.cmds is None:
            return operation(*args)
        previous = self._read()
        if previous is None or (self.names and previous != self.names[-1]):
            self.blocked = True
        marker = "Maya Codex " + uuid.uuid4().hex
        try:
            return operation(*args, chunk_name=marker)
        finally:
            # Failed scripts can leave undoable partial changes. An empty
            # chunk, on the other hand, leaves the previous queue head intact.
            head = self._read()
            if head == marker:
                self.names.append(marker)
            elif head is None or head != previous:
                self.blocked = True

    def undo(self):
        count = 0
        while self.available():
            expected = self.names[-1]
            try:
                self.cmds.undo()
                if self.cmds.undoInfo(query=True, redoName=True) != expected:
                    self.blocked = True
                    break
            except Exception:
                self.blocked = True
                break
            self.names.pop()
            count += 1
        return count
