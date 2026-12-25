"""
The site's AI client. Everything here speaks Gemini's format (generateContent, REST, standard library only: no SDK).
https://ai.google.dev/api/generate-content

Two services can answer, set in backend/.env:
    OPENROUTER_API_KEY=...      used when it is set (ai/openrouter.py translates; paid per use, very cheap models)
    GEMINI_API_KEY=...          else Google's free tier (key from https://aistudio.google.com, no credit card)
Without either, generate() raises AIUnavailable and the pages say that Bazz can't answer right now.
"""

import base64
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.core.cache import cache
from django.utils import timezone

from . import openrouter

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 25


class AIUnavailable(Exception):
    """No key, no credits or quota left, network problem, or a reply we can't use. The API answers 503."""


def enabled() -> bool:
    return bool(settings.OPENROUTER_API_KEY or settings.GEMINI_API_KEY)


def generate(
    contents: list,
    *,
    system: str = "",
    tools: list | None = None,
    tool_config: dict | None = None,
    temperature: float = 0.5,
    max_output_tokens: int = 4096,
    json_schema: dict | None = None,
    openrouter_model: str = "",
    effort: str = "none",
) -> dict:
    """
    One generateContent call. `contents` is the conversation: [{"role": "user"|"model", "parts": [...]}].
    Returns the model's reply content {"role": "model", "parts": [...]} — append it to `contents` unchanged
    (it can carry thought signatures that must be sent back as-is in the next turn).
    With json_schema the reply is JSON in that shape (read it with json_of).
    openrouter_model and effort are for OpenRouter only: another model than OPENROUTER_MODEL, and how much it may think.
    """
    if not enabled():
        raise AIUnavailable("No OPENROUTER_API_KEY or GEMINI_API_KEY set.")
    _count_request(5 if openrouter_model else 1)  # another model = the shelf reader's, about 5 times the price
    if settings.OPENROUTER_API_KEY:
        return openrouter.generate(
            contents,
            system=system,
            tools=tools,
            tool_config=tool_config,
            max_output_tokens=max_output_tokens,
            json_schema=json_schema,
            model=openrouter_model,
            effort=effort,
        )
    body = {
        "contents": contents,
        "generationConfig": {"temperature": temperature, "maxOutputTokens": max_output_tokens},
    }
    if json_schema:
        body["generationConfig"] |= {"responseMimeType": "application/json", "responseSchema": json_schema}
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
        if exc.code == 400:  # a request Gemini refuses: say why, so the server log shows it
            reason += ": " + exc.read().decode("utf-8", "replace")[:300]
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


def _count_request(cost: int) -> None:
    """Raises AIUnavailable when the whole site has used today's requests (settings.AI_REQUESTS_PER_DAY)."""
    key = f"ai-requests:{timezone.localdate()}"
    cache.add(key, 0, 60 * 60 * 24)
    if cache.get(key, 0) + cost > settings.AI_REQUESTS_PER_DAY:
        raise AIUnavailable("The site's AI requests for today are used up (AI_REQUESTS_PER_DAY)")
    cache.incr(key, cost)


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


def json_of(content: dict) -> dict:
    """The JSON answer of a call made with json_schema."""
    try:
        data = json.loads(text_of(content))
    except ValueError as exc:
        raise AIUnavailable("The AI's answer was not JSON") from exc
    if not isinstance(data, dict):
        raise AIUnavailable("The AI's answer was not a JSON object")
    return data


def image_part(data: bytes, mime_type: str = "image/jpeg") -> dict:
    """A picture to send in a "user" turn."""
    return {"inlineData": {"mimeType": mime_type, "data": base64.b64encode(data).decode("ascii")}}


def reply_language() -> str:
    """The site language of this request, as told to Gemini."""
    from django.utils import translation

    return "Hebrew" if (translation.get_language() or "").startswith("he") else "English"


def writing_note(user) -> str:
    """How to write in the reply language. In Hebrew with an example, or cheap models fall back to the masculine."""
    if reply_language() != "Hebrew":
        return "Simple, natural English."
    form = {
        "female": "Address the reader as a woman: את, לחצי, תוכלי, שלך.",
        "male": "Address the reader as a man: אתה, לחץ, תוכל, שלך.",
    }.get(reader_gender(user), "Don't address the reader as a man or a woman: לוחצים, אפשר, כדאי.")
    return f"Simple, natural, correct Hebrew. {form} Never write forms like את/ה."


def reader_gender(user) -> str:
    """Grammar only (Hebrew "you" differs for a man and a woman); never the name or email."""
    return {"M": "male", "F": "female"}.get(getattr(user, "gender", ""), "unknown")
