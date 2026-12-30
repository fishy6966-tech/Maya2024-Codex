"""Custom HTTPS endpoints. The saved profile contains connection metadata only."""
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from urllib.parse import urlsplit, urlunsplit

from PySide2 import QtCore as C


PREF = Path(__file__).resolve().parents[1] / "gateways.json"
PROTOCOLS = {
    "chat": "OpenAI Chat Completions",
    "openai": "OpenAI Responses",
    "claude": "Anthropic Messages",
    "gemini": "Gemini GenerateContent",
}


@dataclass(frozen=True)
class Gateway:
    label: str
    protocol: str
    root: str
    model: str
    network: str = "system"

    @classmethod
    def parse(cls, label, protocol, root, model, network="system"):
        label, root, model = label.strip(), root.strip(), model.strip()
        if not label or len(label) > 60 or any(ord(c) < 32 for c in label):
            raise ValueError("请输入 1 至 60 个字符的显示名称。")
        if network not in ("system", "direct"):
            raise ValueError("请选择网络连接方式。")
        if protocol not in PROTOCOLS:
            raise ValueError("请选择 API 协议。")
        try:
            url = urlsplit(root)
            host, port = url.hostname, url.port
        except ValueError:
            raise ValueError("API 地址格式不正确。") from None
        if (url.scheme != "https" or not host or url.username is not None or
                "?" in root or "#" in root or "\\" in root or not root.isascii() or
                any(ord(c) <= 32 or ord(c) >= 127 for c in root) or port == 0):
            raise ValueError("请使用带主机名的 HTTPS 基础地址，且不含账号、查询参数或片段。")
        path = url.path.rstrip("/")
        if re.search(r"/(?:chat/completions|responses|messages|models)$|:generateContent$", path):
            raise ValueError("请输入 API 基础地址，例如 https://gateway.example/v1。")
        if len(model) > 200 or any(ord(c) <= 32 or ord(c) >= 127 for c in model):
            raise ValueError("请输入中转站提供的模型 ID，或留空自动获取。")
        return cls(label, protocol, urlunsplit((url.scheme, url.netloc.lower(), path, "", "")), model, network)


def load():
    try:
        data = json.loads(PREF.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    profiles = {}
    if isinstance(data, dict):
        for identifier, fields in data.items():
            if not re.fullmatch(r"gateway-[a-f0-9]{32}", identifier) or not isinstance(fields, dict):
                continue
            try:
                profiles[identifier] = Gateway.parse(**fields)
            except (TypeError, ValueError, AttributeError):
                continue
    return profiles


def save(profiles):
    data = json.dumps({key: asdict(config) for key, config in profiles.items()},
                      ensure_ascii=False, indent=2).encode("utf-8")
    file = C.QSaveFile(str(PREF))
    if not file.open(C.QIODevice.WriteOnly):
        raise OSError("无法保存自定义连接。")
    if file.write(data) != len(data):
        file.cancelWriting()
        raise OSError("无法写入自定义连接。")
    if not file.commit():
        raise OSError("无法保存自定义连接。")
