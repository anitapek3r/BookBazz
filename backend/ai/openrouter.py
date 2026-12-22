"""
OpenRouter (https://openrouter.ai): one key for many AI models, paid per use from prepaid credits. When OPENROUTER_API_KEY
is set, gemini.generate() sends every AI request of the site here instead of to Google.

The rest of the app speaks one format, Gemini's (`contents` with `parts`); this file translates a request to OpenRouter's
chat format and the answer back, so the agent, the chat and the cover reader don't know which service answers.
Standard library only, like gemini.py. The model is a setting (OPENROUTER_MODEL): it must be able to use tools, read
pictures and answer in a JSON schema.
"""

import json
import urllib.error
import urllib.request

from django.conf import settings

API_URL = "https://openrouter.ai/api/v1/chat/completions"
TIMEOUT_SECONDS = 40


def generate(contents, *, system="", tools=None, tool_config=None, max_output_tokens=4096, json_schema=None) -> dict:
    """The same call as gemini.generate, answered by OpenRouter. Raises gemini.AIUnavailable."""
    from .gemini import AIUnavailable

    body = {
        "model": settings.OPENROUTER_MODEL,
        "messages": ([{"role": "system", "content": system}] if system else []) + to_messages(contents),
        "max_tokens": max_output_tokens,
        # Only companies that don't collect what they get (the privacy policy promises it).
        "provider": {"data_collection": "deny"},
        "reasoning": {"effort": "none"},  # quick, cheap answers: no hidden "thinking" to pay for
    }
    if tools:
        body["tools"] = [
            {"type": "function", "function": declaration}
            for group in tools
            for declaration in group["functionDeclarations"]
        ]
        only = ((tool_config or {}).get("functionCallingConfig") or {}).get("allowedFunctionNames")
        # Not every host can force a tool call (for some models none can), so this is only a request: the agent
        # reminds a model that answers in plain text (agent.ai_suggest).
        body["tool_choice"] = {"type": "function", "function": {"name": only[0]}} if only else "required"
    if json_schema:
        body["provider"]["require_parameters"] = True  # only hosts that keep to the schema
        body["response_format"] = {
            "type": "json_schema",
            "json_schema": {"name": "answer", "strict": True, "schema": to_json_schema(json_schema)},
        }
    request = urllib.request.Request(
        API_URL,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {settings.OPENROUTER_API_KEY}"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        known = {401: "the key is wrong", 402: "no credits left", 429: "too many requests"}
        reason = known.get(exc.code) or f"HTTP {exc.code}: {_body(exc)}"
        raise AIUnavailable(f"OpenRouter: {reason}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise AIUnavailable("OpenRouter is not responding") from exc
    try:
        return to_content(data["choices"][0]["message"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        # a host that fails after accepting the request answers 200 with an "error" instead of "choices"
        raise AIUnavailable(f"OpenRouter gave no answer: {str(data)[:300]}") from exc


def _body(exc) -> str:
    try:
        return exc.read().decode("utf-8", "replace")[:300]
    except (OSError, AttributeError):
        return ""


def to_messages(contents: list) -> list[dict]:
    """Gemini's conversation as chat messages. Tool calls get ids by position: a tool's answers always follow its calls
    in the same order."""
    messages, ids = [], []
    for turn, content in enumerate(contents):
        parts = content.get("parts", [])
        text = "".join(p["text"] for p in parts if "text" in p)
        if content.get("role") == "model":
            calls = [p["functionCall"] for p in parts if "functionCall" in p]
            ids = [f"call_{turn}_{i}" for i in range(len(calls))]
            message = {"role": "assistant", "content": text or None}
            if calls:
                message["tool_calls"] = [
                    {
                        "id": call_id,
                        "type": "function",
                        "function": {"name": call["name"], "arguments": json.dumps(call.get("args") or {})},
                    }
                    for call_id, call in zip(ids, calls, strict=True)
                ]
            messages.append(message)
            continue
        answers = [p["functionResponse"] for p in parts if "functionResponse" in p]
        for call_id, answer in zip(ids, answers, strict=False):
            content_text = json.dumps(answer["response"], ensure_ascii=False)
            messages.append({"role": "tool", "tool_call_id": call_id, "content": content_text})
        pictures = [
            {"type": "image_url", "image_url": {"url": f"data:{d['mimeType']};base64,{d['data']}"}}
            for d in (p["inlineData"] for p in parts if "inlineData" in p)
        ]
        if pictures:
            messages.append({"role": "user", "content": [*pictures, {"type": "text", "text": text}]})
        elif text:
            messages.append({"role": "user", "content": text})
    return messages


def to_content(message: dict) -> dict:
    """The model's chat message in Gemini's format."""
    parts = [{"text": message["content"]}] if message.get("content") else []
    for call in message.get("tool_calls") or []:
        function = call["function"]
        args = json.loads(function.get("arguments") or "{}")
        parts.append({"functionCall": {"name": function["name"], "args": args if isinstance(args, dict) else {}}})
    if not parts:
        raise ValueError("empty answer")
    return {"role": "model", "parts": parts}


def to_json_schema(schema: dict) -> dict:
    """Gemini's schema ("OBJECT", nullable) as standard JSON Schema in strict form: every property is required and
    nothing else is allowed."""
    kind = schema["type"].lower()
    out = {"type": [kind, "null"] if schema.get("nullable") else kind}
    if "enum" in schema:
        out["enum"] = list(schema["enum"])
    if kind == "array":
        out["items"] = to_json_schema(schema["items"])
    if kind == "object":
        out["properties"] = {name: to_json_schema(value) for name, value in schema["properties"].items()}
        out["required"] = list(schema["properties"])
        out["additionalProperties"] = False
    return out
