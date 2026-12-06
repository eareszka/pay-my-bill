import logging
from unittest.mock import MagicMock

import pytest

from app import create_app, monitoring
from tests.unit.test_production_config import REAL_KEY, deployed


def test_scrub_drops_everything_personal() -> None:
    event = {
        "request": {
            "url": "https://yearnly.app/reset/abc.def-123",
            "method": "POST",
            "data": {"password": "hunter22"},
            "cookies": {"session": "s3cret"},
            "headers": {"Authorization": "x"},
            "query_string": "token=abc",
            "env": {"REMOTE_ADDR": "1.2.3.4"},
        },
        "user": {"ip_address": "1.2.3.4"},
    }
    scrubbed = monitoring.scrub(event, None)
    assert scrubbed["request"] == {"url": "https://yearnly.app/reset/[token]", "method": "POST"}
    assert "user" not in scrubbed


@pytest.mark.parametrize(
    ("url", "clean"),
    [
        ("https://yearnly.app/verify/tok", "https://yearnly.app/verify/[token]"),
        (
            "https://yearnly.app/gifts/answer/tok/confirm",
            "https://yearnly.app/gifts/answer/[token]/confirm",
        ),
        ("https://yearnly.app/posts/4", "https://yearnly.app/posts/4"),
    ],
)
def test_scrub_cuts_tokens_out_of_urls(url: str, clean: str) -> None:
    assert monitoring.scrub({"request": {"url": url}}, None)["request"]["url"] == clean


def test_scrub_drops_frame_variables_and_breadcrumbs() -> None:
    # A mail failure's frames held the recipient, the email body, and the app config (#342).
    def frames() -> dict[str, object]:
        local = {"to": "alice@example.com", "cfg": {"SECRET_KEY": "k"}}
        return {"frames": [{"function": "send_email", "vars": local}]}

    event = {
        "exception": {"values": [{"type": "OSError", "value": "down", "stacktrace": frames()}]},
        "threads": {"values": [{"stacktrace": frames()}]},
        "breadcrumbs": {"values": [{"message": "Email to alice@example.com"}]},
    }
    scrubbed = monitoring.scrub(event, None)
    assert scrubbed["exception"]["values"][0]["stacktrace"]["frames"] == [
        {"function": "send_email"}
    ]
    assert scrubbed["threads"]["values"][0]["stacktrace"]["frames"] == [{"function": "send_email"}]
    assert "breadcrumbs" not in scrubbed
    assert "alice@example.com" not in str(scrubbed)


def test_scrub_cuts_tokens_out_of_messages() -> None:
    event = {
        "message": "failed on /verify/tok1",
        "logentry": {
            "message": "Exception on /reset/tok2 [POST]",
            "formatted": "Exception on /reset/tok2 [POST]",
            "params": ["/gifts/answer/tok3/confirm", 4],
        },
        "exception": {"values": [{"type": "ValueError", "value": "bad link /reset/tok4"}]},
    }
    scrubbed = monitoring.scrub(event, None)
    for token in ("tok1", "tok2", "tok3", "tok4"):
        assert token not in str(scrubbed)
    assert scrubbed["logentry"]["formatted"] == "Exception on /reset/[token] [POST]"
    assert scrubbed["logentry"]["params"] == ["/gifts/answer/[token]/confirm", 4]
    named = monitoring.scrub({"logentry": {"params": {"path": "/verify/tok5"}}}, None)
    assert named["logentry"]["params"] == {"path": "/verify/[token]"}


def test_server_log_names_the_path_without_its_token(caplog: pytest.LogCaptureFixture) -> None:
    app = create_app(
        {"TESTING": True, "PROPAGATE_EXCEPTIONS": False, "SQLALCHEMY_DATABASE_URI": "sqlite://"}
    )

    @app.get("/reset/<token>/boom")
    def boom(token: str) -> str:
        raise RuntimeError("boom")

    with caplog.at_level(logging.ERROR, logger=app.logger.name):
        response = app.test_client().get("/reset/s3cret-token/boom")
    assert response.status_code == 500
    assert "Exception on /reset/[token]/boom [GET]" in caplog.text
    assert "s3cret-token" not in caplog.text


def test_no_dsn_means_no_sentry(monkeypatch: pytest.MonkeyPatch) -> None:
    init = MagicMock()
    monkeypatch.setattr("sentry_sdk.init", init)
    assert monitoring.init("", "https://yearnly.app") is False
    init.assert_not_called()


def test_production_reports_errors_and_hides_sql_values(monkeypatch: pytest.MonkeyPatch) -> None:
    init = MagicMock()
    monkeypatch.setattr("sentry_sdk.init", init)
    deployed(
        monkeypatch,
        SECRET_KEY=REAL_KEY,
        APP_URL="https://yearnly.app",
        SENTRY_DSN="https://key@o1.ingest.sentry.io/1",
    )
    app = create_app()
    assert app.config["SQLALCHEMY_ENGINE_OPTIONS"]["hide_parameters"] is True
    kwargs = init.call_args.kwargs
    assert kwargs["dsn"] == "https://key@o1.ingest.sentry.io/1"
    assert kwargs["send_default_pii"] is False
    assert kwargs["max_request_body_size"] == "never"
    assert kwargs["include_local_variables"] is False
    assert kwargs["max_breadcrumbs"] == 0
    assert kwargs["before_send"] is monitoring.scrub


def test_development_never_reports(monkeypatch: pytest.MonkeyPatch) -> None:
    init = MagicMock()
    monkeypatch.setattr("sentry_sdk.init", init)
    deployed(monkeypatch, "development", SENTRY_DSN="https://key@o1.ingest.sentry.io/1")
    create_app()
    init.assert_not_called()
