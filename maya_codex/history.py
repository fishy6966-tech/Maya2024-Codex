"""Per-conversation local transcripts with optional assistant display names."""
from datetime import datetime
import json
import os
from pathlib import Path
import re
import tempfile
import time
import uuid


_ID = re.compile(r"[0-9a-f]{32}")
_LIMIT = 12000
_MAX_BYTES = 32 * 1024 * 1024


def _clean(messages):
    if not isinstance(messages, list):
        raise ValueError("无效的消息列表。")
    cleaned = []
    for m in messages:
        if (not isinstance(m, dict) or m.get("role") not in ("user", "assistant", "note")
                or not isinstance(m.get("text"), str)):
            raise ValueError("无效的聊天消息。")
        m["text"].encode("utf-8")  # reject unpaired surrogate escapes from damaged JSON
        msg = {"role": m["role"], "text": m["text"]}
        if isinstance(m.get("image"), bool):
            msg["image"] = m["image"]
        if m["role"] == "assistant" and isinstance(m.get("source"), str):
            source = " ".join(m["source"].split())[:80]
            if source:
                source.encode("utf-8")
                msg["source"] = source
        cleaned.append(msg)
    return cleaned


def _metadata(chat_id, messages, model, timestamp):
    if not isinstance(model, str) or type(timestamp) is not int:
        raise ValueError("无效的聊天记录。")
    model.encode("utf-8")
    title = next((" ".join(m["text"].split()) for m in messages
                  if m["role"] == "user" and m["text"].strip()), "未命名对话")
    return {"id": chat_id, "title": title[:48] + ("…" if len(title) > 48 else ""),
            "updated": datetime.fromtimestamp(timestamp / 1e9).strftime("%Y-%m-%d %H:%M"),
            "model": model, "count": sum(m["role"] != "note" for m in messages)}


class History:
    """The root is the history directory itself. Reads never create files."""

    def __init__(self, root=None):
        self.root = Path(root) if root is not None else Path(__file__).resolve().parents[1] / "history"

    def _path(self, chat_id):
        if not isinstance(chat_id, str) or not _ID.fullmatch(chat_id):
            raise ValueError("无效的对话编号。")
        path = self.root / (chat_id + ".json")
        if path.is_symlink() or path.resolve().parent != self.root.resolve():
            raise ValueError("无效的历史文件路径。")
        return path

    def save(self, chat_id, messages, model=""):
        if chat_id is None:
            chat_id = uuid.uuid4().hex
        path = self._path(chat_id)
        messages = _clean(messages)
        now = time.time_ns()
        meta = _metadata(chat_id, messages, model, now)
        if path.exists():
            old = self.load(chat_id)
            for name in ("custom_title", "pinned", "archived"):
                meta[name] = old[name]
            meta["title"] = meta["custom_title"] or meta["title"]
        self._write(path, dict(meta, updated_ns=now, messages=messages))
        return chat_id

    def update(self, chat_id, field, value):
        row = self.load(chat_id)
        if field == "title" and isinstance(value, str) and value.strip():
            row["custom_title"] = row["title"] = " ".join(value.split())[:80]
        elif field in ("pinned", "archived") and type(value) is bool:
            row[field] = value
            if value:
                row["archived" if field == "pinned" else "pinned"] = False
        else:
            raise ValueError("无效的对话设置。")
        self._write(self._path(chat_id), row)

    def _write(self, path, record):
        data = json.dumps(dict(record, version=1),
                          ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        if len(data) > _MAX_BYTES:
            raise ValueError("此对话已超出 32 MB，请新建对话。")
        self.root.mkdir(parents=True, exist_ok=True)
        # Same-volume replacement keeps the last complete transcript on failure.
        f = tempfile.NamedTemporaryFile(dir=self.root, prefix=".history-", delete=False)
        temp = Path(f.name)
        try:
            with f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)

    def load(self, chat_id):
        path = self._path(chat_id)
        if path.stat().st_size > _MAX_BYTES:
            raise ValueError("历史记录过大。")
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(obj, dict) or obj.get("id") != chat_id or obj.get("version") != 1:
                raise ValueError
            messages = _clean(obj["messages"])
            updated = obj["updated_ns"]
            meta = _metadata(chat_id, messages, obj["model"], updated)
            custom = obj.get("custom_title")
            custom = " ".join(custom.split())[:80] if isinstance(custom, str) else ""
            custom.encode("utf-8")
            meta["title"] = custom or meta["title"]
            return dict(meta, updated_ns=updated, messages=messages, custom_title=custom,
                        pinned=obj.get("pinned") is True, archived=obj.get("archived") is True)
        except (KeyError, ValueError, OverflowError, RecursionError) as exc:
            raise ValueError("无法读取此对话，原文件已保留。") from exc

    def list(self, searchable=False):
        rows = []
        for path in self.root.glob("*.json"):
            try:
                row = self.load(path.stem)
            except (ValueError, OSError, RuntimeError):
                # Leave unreadable files intact and let other conversations open.
                continue
            messages = row.pop("messages")
            if searchable:
                row["body"] = "\n".join(m["text"] for m in messages if m["role"] != "note")
            rows.append(row)
        rows.sort(key=lambda row: row["updated_ns"], reverse=True)
        for row in rows:
            row.pop("updated_ns")
        return rows

    def delete(self, chat_id):
        self._path(chat_id).unlink(missing_ok=True)

    @staticmethod
    def context(messages):
        """Return a valid JSON string of recent quoted turns including the newest text."""
        def encode(role, text):
            return json.dumps({"role": role, "text": text}, ensure_ascii=False, separators=(",", ":"))

        chunks = []
        remaining = _LIMIT - 2  # array delimiters
        for m in reversed(messages):
            if not isinstance(m, dict) or m.get("role") not in ("user", "assistant"):
                continue
            text = m.get("text")
            if not isinstance(text, str) or not text.strip():
                continue
            role = m["role"]
            remaining -= int(bool(chunks))
            encoded = encode(role, text[-_LIMIT:])
            if len(encoded) > remaining:
                # JSON escaping can expand newlines, quotes, and control characters.
                low, high = 0, min(remaining, len(text))
                while low < high:
                    n = (low + high + 1) // 2
                    if len(encode(role, "…" + text[-n:])) <= remaining:
                        low = n
                    else:
                        high = n - 1
                if low:
                    chunks.append(encode(role, "…" + text[-low:]))
                break
            chunks.append(encoded)
            remaining -= len(encoded)
        return "[" + ",".join(reversed(chunks)) + "]"
