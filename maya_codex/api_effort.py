"""Supported effort choices and request fields for native model APIs."""

LEVELS = ("none", "minimal", "low", "medium", "high", "xhigh", "max")
STANDARD = ("low", "medium", "high")


def model_spec(provider, name, entry=None, custom=False):
    entry = entry or {}
    model = name.lower().rsplit("/", 1)[-1]
    capabilities = entry.get("capabilities") or {}
    declared = entry.get("supportedReasoningEfforts", entry.get("supported_effort_levels"))
    adaptive = False

    if isinstance(declared, list):
        values = [item.get("reasoningEffort") if isinstance(item, dict) else item for item in declared]
        levels = tuple(level for level in LEVELS if level in values)
    elif provider == "claude" and "effort" in capabilities:
        detail = capabilities["effort"] or {}
        levels = tuple(level for level in LEVELS if (detail.get(level) or {}).get("supported"))
    else:
        levels = _known_levels(provider, model, custom)

    if provider == "gemini" and model.startswith("gemini-2.5"):
        levels = tuple(level for level in levels if level in STANDARD)

    if provider == "claude":
        if "thinking" in capabilities:
            thinking = capabilities["thinking"] or {}
            adaptive = bool(((thinking.get("types") or {}).get("adaptive") or {}).get("supported"))
        else:
            adaptive = model.startswith(("claude-opus-4-6", "claude-opus-4-7", "claude-opus-4-8",
                                         "claude-sonnet-4-6", "claude-opus-5", "claude-sonnet-5",
                                         "claude-haiku-5-5", "claude-fable-5"))

    options = ("default", *levels) if levels else ()
    return {
        "model": name,
        "supportedReasoningEfforts": [{"reasoningEffort": level} for level in options],
        "defaultReasoningEffort": "default" if options else None,
        "adaptiveThinking": adaptive,
    }


def _known_levels(provider, model, custom):
    if provider == "deepseek":
        return ("none", "low", "high", "max")
    if provider in ("openai", "chat"):
        if model.startswith(("gpt-4", "gpt-3", "o1-mini")) or "-chat" in model:
            return ()
        if model.startswith("gpt-6"):
            return (*STANDARD, "xhigh", "max") if provider == "openai" else (*STANDARD, "xhigh")
        if model.startswith("gpt-5") and "-pro" not in model:
            return (*STANDARD, "xhigh") if model.startswith(("gpt-5.2", "gpt-5.3", "gpt-5.4", "gpt-5.5")) else STANDARD
        if model.startswith(("o1", "o3", "o4")) and "-pro" not in model:
            return STANDARD
        return STANDARD if custom else ()
    if provider == "gemini":
        if model.startswith(("gemini-4-neon", "gemini-4-hydrogen")):
            return (*STANDARD, "xhigh")
        if model.startswith("gemini-helium"):
            return ("minimal", *STANDARD, "xhigh")
        if model.startswith("gemini-3-pro"):
            return ("low", "high")
        if model.startswith(("gemini-3-flash", "gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.6-flash")):
            return ("minimal", *STANDARD)
        return STANDARD if model.startswith(("gemini-2.5", "gemini-3", "gemini-4")) else ()
    if provider == "claude":
        if model.startswith(("claude-opus-4-5", "claude-opus-4-6")):
            return (*STANDARD, "max")
        if model.startswith("claude-sonnet-4-6"):
            return STANDARD
        if model.startswith(("claude-opus-4-7", "claude-opus-4-8", "claude-opus-5", "claude-fable-5")):
            return (*STANDARD, "xhigh", "max")
        if model.startswith(("claude-sonnet-5", "claude-haiku-5-5")):
            return (*STANDARD, "xhigh")
    return ()


def apply(body, provider, spec, effort):
    allowed = {item["reasoningEffort"] for item in spec["supportedReasoningEfforts"]}
    explicit = effort in allowed and effort != "default"
    if provider == "deepseek":
        thinking = explicit and effort != "none"
        body["thinking"] = {"type": "enabled" if thinking else "disabled"}
        if thinking:
            body["reasoning_effort"] = effort
    elif explicit:
        if provider == "openai":
            body["reasoning"] = {"effort": effort}
        elif provider == "chat":
            body["reasoning_effort"] = effort
        elif provider == "claude":
            body["output_config"] = {"effort": effort}
            if spec.get("adaptiveThinking"):
                body["thinking"] = {"type": "adaptive"}
        elif provider == "gemini":
            if spec["model"].lower().rsplit("/", 1)[-1].startswith("gemini-2.5"):
                settings = {"thinkingBudget": {"low": 1024, "medium": 4096, "high": 8192}[effort]}
            else:
                settings = {"thinkingLevel": effort.upper()}
            body["generationConfig"] = {"thinkingConfig": settings}
    return body
