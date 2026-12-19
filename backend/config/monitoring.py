"""
Error reports to Sentry, only when SENTRY_DSN is set. A report says which line failed, not who was using the site:
no names, addresses, cookies, request bodies, variables or query strings (the chat socket's has the login token).
"""

import re

import sentry_sdk

PRIVATE = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.-]+"  # an email address
    r"|(?<=token=)[^&\s\"']+"
    r"|(?<=DETAIL:).*",  # PostgreSQL repeats the refused values here: "Key (email)=(...) already exists."
)


def _scrub(value):
    if isinstance(value, str):
        return PRIVATE.sub("[removed]", value)
    if isinstance(value, dict):
        return {key: _scrub(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_scrub(item) for item in value]
    return value


def clean(event, hint=None):
    request = event.get("request") or {}
    for key in ("query_string", "cookies", "headers", "data", "env"):
        request.pop(key, None)
    if "url" in request:
        request["url"] = request["url"].split("?")[0]
    event.pop("user", None)
    event.pop("breadcrumbs", None)
    return _scrub(event)


def start(dsn: str, environment: str, **options) -> None:
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        before_send=clean,
        max_request_body_size="never",
        data_collection={
            "user_info": False,
            "cookies": {"mode": "off"},
            "http_headers": {"request": {"mode": "off"}, "response": {"mode": "off"}},
            "http_bodies": [],
            "url_query_params": {"mode": "off"},
            "database_query_data": False,
            "stack_frame_variables": False,
        },
        **options,
    )
