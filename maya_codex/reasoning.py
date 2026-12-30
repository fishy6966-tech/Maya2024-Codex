"""Model-specific reasoning options advertised by the connected Codex server."""
import json
from pathlib import Path
import tempfile

PREF = Path(__file__).resolve().parents[1] / "reasoning.json"
LABELS = {
    "default": "默认",
    "none": "关闭", "minimal": "最低", "low": "低", "medium": "中",
    "high": "高", "xhigh": "超高", "max": "最大", "ultra": "极致", "persistent": "持续",
}


def choices(model):
    """Use only capabilities from this model. Leave unknown defaults to the server."""
    options = {}
    for item in model.get("supportedReasoningEfforts") or []:
        if not isinstance(item, dict):
            continue
        key = item.get("reasoningEffort")
        if isinstance(key, str) and key.strip():
            options[key] = LABELS.get(key, key)
    return options


def load():
    try:
        values = json.loads(PREF.read_text(encoding="utf-8"))
        if isinstance(values, dict):
            return {k:v for k,v in values.items() if isinstance(v, str)}
    except (OSError, ValueError):
        pass
    return {}


def save(values):
    with tempfile.NamedTemporaryFile("w", dir=PREF.parent, encoding="utf-8", delete=False) as f:
        tmp = Path(f.name)
        json.dump(values, f, ensure_ascii=False, indent=2)
    try:
        tmp.replace(PREF)
    finally:
        tmp.unlink(missing_ok=True)
