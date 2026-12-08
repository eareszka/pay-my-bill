"""Error reports to Sentry when SENTRY_DSN is set (#259, PB-15).

Nothing personal leaves: no request bodies, cookies, headers, query strings, user,
stack-frame variables, or breadcrumbs (#342), and the one-tap links' tokens are cut out
of URLs, log messages, and exception text.
"""

from typing import Any

import sentry_sdk
from sentry_sdk.integrations.flask import FlaskIntegration

from app.urls import without_tokens


def _clean(value: Any) -> Any:
    return without_tokens(value) if isinstance(value, str) else value


def _drop_frame_vars(section: Any) -> None:
    for value in (section or {}).get("values") or []:
        for frame in (value.get("stacktrace") or {}).get("frames") or []:
            frame.pop("vars", None)


def scrub(event: Any, hint: Any) -> Any:
    request = event.get("request")
    if request:
        for key in ("data", "cookies", "headers", "query_string", "env"):
            request.pop(key, None)
        if "url" in request:
            request["url"] = _clean(request["url"])
    event.pop("user", None)
    event.pop("breadcrumbs", None)
    _drop_frame_vars(event.get("exception"))
    _drop_frame_vars(event.get("threads"))
    for value in (event.get("exception") or {}).get("values") or []:
        if "value" in value:
            value["value"] = _clean(value["value"])
    logentry = event.get("logentry")
    if logentry:
        for key in ("message", "formatted"):
            if key in logentry:
                logentry[key] = _clean(logentry[key])
        params = logentry.get("params")
        if isinstance(params, dict):
            logentry["params"] = {key: _clean(param) for key, param in params.items()}
        elif isinstance(params, list | tuple):
            logentry["params"] = [_clean(param) for param in params]
    if "message" in event:
        event["message"] = _clean(event["message"])
    return event


def init(dsn: str, environment: str) -> bool:
    if not dsn:
        return False
    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        integrations=[FlaskIntegration(transaction_style="endpoint")],
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
        max_breadcrumbs=0,
        traces_sample_rate=0,
        before_send=scrub,
    )
    return True
