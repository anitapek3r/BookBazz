"""
A tiny client for Google's Gemini API (generateContent, REST, standard library only — no SDK).
https://ai.google.dev/api/generate-content

Free tier: make a key at https://aistudio.google.com (no credit card, no billing account → nothing can be
charged; over the limit Google answers 429 and we fall back to the built-in logic). Put it in backend/.env:
    GEMINI_API_KEY=...          GEMINI_MODEL=gemini-3.5-flash   (optional, the default)
"""

import json
import urllib.error
import urllib.request

from django.conf import settings

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 25


class AIUnavailable(Exception):
    """No key, quota used up (429), network problem, or a reply we can't use. Callers fall back."""


def enabled() -> bool:
    return bool(getattr(settings, "GEMINI_API_KEY", ""))


def generate(
    contents: list,
    *,
    system: str = "",
    tools: list | None = None,
    tool_config: dict | None = None,
    temperature: float = 0.5,
    max_output_tokens: int = 4096,
) -> dict:
    """
    One generateContent call. `contents` is the conversation: [{"role": "user"|"model", "parts": [...]}].
    Returns the model's reply content {"role": "model", "parts": [...]} — append it to `contents` unchanged
    (it can carry thought signatures that must be sent back as-is in the next turn).
    """
    if not enabled():
        raise AIUnavailable("No GEMINI_API_KEY set.")
    body = {
        "contents": contents,
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_output_tokens},
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    if tools:
        body["tools"] = tools
    if tool_config:
        body["toolConfig"] = tool_config
    request = urllib.request.Request(
        API_URL.format(model=settings.GEMINI_MODEL),
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": settings.GEMINI_API_KEY},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        reason = "free quota used up" if exc.code == 429 else f"HTTP {exc.code}"
        raise AIUnavailable(f"Gemini: {reason}") from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise AIUnavailable("Gemini is not responding") from exc
    try:
        content = data["candidates"][0]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIUnavailable("Gemini returned no answer") from exc
    content.setdefault("role", "model")
    content.setdefault("parts", [])
    return content


def text_of(content: dict) -> str:
    return "".join(p.get("text", "") for p in content.get("parts", []) if not p.get("thought")).strip()


def function_calls(content: dict) -> list[tuple[str, dict]]:
    return [
        (p["functionCall"].get("name", ""), p["functionCall"].get("args") or {})
        for p in content.get("parts", [])
        if "functionCall" in p
    ]


def function_response(name: str, response: dict) -> dict:
    """The part that answers a function call (send it in a "user" turn)."""
    return {"functionResponse": {"name": name, "response": response}}
