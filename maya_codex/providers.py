"""Native API formats for the four HTTPS providers."""
from dataclasses import dataclass
import json
from urllib.parse import quote

from . import protocol, api_effort


@dataclass(frozen=True)
class Provider:
    label: str
    root: str
    env: str


PROVIDERS = {
    "openai": Provider("OpenAI API", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    "gemini": Provider("Gemini API", "https://generativelanguage.googleapis.com/v1beta", "GEMINI_API_KEY"),
    "claude": Provider("Claude API", "https://api.anthropic.com/v1", "ANTHROPIC_API_KEY"),
    "deepseek": Provider("DeepSeek API", "https://api.deepseek.com", "DEEPSEEK_API_KEY"),
}


def headers(provider, key):
    if provider == "gemini":
        return {"x-goog-api-key": key}
    if provider == "claude":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    return {"Authorization": "Bearer " + key}


def models(provider, response, custom=False):
    rows = response["models" if provider == "gemini" else "data"]
    for entry in rows:
        if provider == "gemini":
            name = entry.get("name", "").removeprefix("models/")
            methods = entry.get("supportedGenerationMethods")
            if not custom and (not name.startswith("gemini-") or not methods):
                continue
            if methods is not None and "generateContent" not in methods:
                continue
            if not custom and any(part in name for part in ("tts", "native-audio", "image", "robotics", "embedding", "computer-use")):
                continue
        else:
            name = entry.get("id", "")
            if not custom and provider == "openai" and (
                not name.startswith(("gpt-4o", "gpt-4.1", "gpt-5", "gpt-6", "o1", "o3", "o4")) or
                any(part in name for part in ("audio", "realtime", "transcribe", "tts", "image", "codex", "instruct"))
            ):
                continue
        if name:
            yield api_effort.model_spec(provider, name, entry, custom=custom)


def _image(url):
    mime, delimiter, data = url.removeprefix("data:").partition(";base64,")
    if not delimiter or mime not in ("image/png", "image/jpeg", "image/webp"):
        raise ValueError("截图格式不受支持。")
    return mime, data


class Turn:
    """Carry provider-native tool messages within one turn."""
    def __init__(self, provider, model, inputs, custom=False, effort=None, spec=None):
        self.provider = provider
        self.custom = custom
        self.effort = effort
        self.spec = spec or api_effort.model_spec(provider, model, custom=custom)
        self.model = model.removeprefix("models/") if provider == "gemini" else model
        self.results = []
        self.messages = [self._user(inputs)]

    def _user(self, inputs):
        parts = []
        for item in inputs:
            if item["type"] == "text":
                field = "input_text" if self.provider == "openai" else "text"
                parts.append({"text": item["text"]} if self.provider == "gemini" else
                             {"type": field, "text": item["text"]})
                continue
            url = item["url"]
            mime, data = _image(url)
            if self.provider == "openai":
                parts.append({"type": "input_image", "image_url": url})
            elif self.provider == "chat":
                parts.append({"type": "image_url", "image_url": {"url": url}})
            elif self.provider == "gemini":
                parts.append({"inlineData": {"mimeType": mime, "data": data}})
            elif self.provider == "claude":
                parts.append({"type": "image", "source": {"type": "base64", "media_type": mime, "data": data}})
            else:
                raise ValueError("当前 DeepSeek 连接仅发送文字。")
        if self.provider in ("deepseek", "chat") and all(p["type"] == "text" for p in parts):
            return {"role": "user", "content": "\n".join(part["text"] for part in parts)}
        return {"role": "user", ("parts" if self.provider == "gemini" else "content"): parts}

    def request(self):
        path, body = self._payload()
        return path, api_effort.apply(body, self.provider, self.spec, self.effort)

    def _payload(self):
        tools = [{"name": t["name"], "description": t["description"], "parameters": t["inputSchema"]}
                 for t in protocol.TOOLS]
        instructions = protocol.INSTRUCTIONS.replace("You are Codex,", "You are")
        if self.provider == "openai":
            body = dict(model=self.model, instructions=instructions, input=self.messages,
                        store=False, tools=[dict(t, type="function", strict=False) for t in tools])
            body["include"] = ["reasoning.encrypted_content"]
            return "/responses", body
        if self.provider == "gemini":
            declarations = [dict(name=t["name"], description=t["description"],
                                 parametersJsonSchema=t["parameters"]) for t in tools]
            return "/models/" + quote(self.model, safe="") + ":generateContent", dict(
                systemInstruction={"parts": [{"text": instructions}]}, contents=self.messages,
                tools=[{"functionDeclarations": declarations}])
        if self.provider == "claude":
            return "/messages", dict(model=self.model, system=instructions, max_tokens=4096,
                                     messages=self.messages, tools=[
                                         dict(name=t["name"], description=t["description"], input_schema=t["parameters"])
                                         for t in tools])
        body = dict(model=self.model, messages=[{"role": "system", "content": instructions}, *self.messages],
                    tools=[dict(type="function", function=t) for t in tools])
        return "/chat/completions", body

    def parse(self, response):
        """Return visible text, tool calls and whether generation ended normally."""
        if self.provider == "openai":
            output = response["output"]
            self.messages.extend(output)
            return (
                "".join(p["text"] for item in output if item["type"] == "message"
                        for p in item["content"] if p["type"] in ("output_text", "refusal")
                        and "text" in p) or
                "".join(p.get("refusal", "") for item in output if item["type"] == "message" for p in item["content"]),
                [(i["call_id"], i["name"], i["arguments"]) for i in output if i["type"] == "function_call"],
                response.get("status") == "completed",
            )
        if self.provider == "gemini":
            candidate = (response.get("candidates") or [{}])[0]
            message = candidate.get("content", {})
            self.messages.append(message)
            parts = message.get("parts", [])
            calls = [p["functionCall"] for p in parts if "functionCall" in p]
            return ("".join(p.get("text", "") for p in parts if not p.get("thought")),
                    [(c.get("id"), c["name"], c.get("args", {})) for c in calls],
                    candidate.get("finishReason") == "STOP")
        if self.provider == "claude":
            blocks = response["content"]
            self.messages.append({"role": "assistant", "content": blocks})
            return ("".join(b["text"] for b in blocks if b["type"] == "text"),
                    [(b["id"], b["name"], b["input"]) for b in blocks if b["type"] == "tool_use"],
                    response.get("stop_reason") in ("end_turn", "stop_sequence", "tool_use", "refusal"))
        choice = response["choices"][0]
        message = choice["message"]
        fields = ("role", "content", "tool_calls", "reasoning_content") if self.custom or self.provider == "deepseek" else ("role", "content", "tool_calls")
        self.messages.append({k: message[k] for k in fields if k in message})
        return (message.get("content") or "",
                [(c["id"], c["function"]["name"], c["function"]["arguments"]) for c in message.get("tool_calls") or []],
                choice.get("finish_reason") in ("stop", "tool_calls", "function_call"))

    def add_result(self, identifier, name, text, success):
        if self.provider == "openai":
            self.results.append(dict(type="function_call_output", call_id=identifier, output=text))
        elif self.provider == "gemini":
            result = dict(name=name, response={"result" if success else "error": text})
            if identifier:
                result["id"] = identifier
            self.results.append({"functionResponse": result})
        elif self.provider == "claude":
            self.results.append(dict(type="tool_result", tool_use_id=identifier, content=text, is_error=not success))
        else:
            self.results.append(dict(role="tool", tool_call_id=identifier, content=text))

    def commit_results(self):
        if self.provider in ("openai", "deepseek", "chat"):
            self.messages.extend(self.results)
        elif self.provider == "gemini":
            self.messages.append({"role": "user", "parts": self.results})
        else:
            self.messages.append({"role": "user", "content": self.results})
        self.results = []
