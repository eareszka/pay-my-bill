import pytest
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import func, select

from app.extensions import db
from app.models import User


@pytest.mark.parametrize(
    ("path", "heading"), [("/terms", b"Terms of Service"), ("/privacy", b"Privacy Policy")]
)
def test_legal_pages_render(client: FlaskClient, path: str, heading: bytes) -> None:
    resp = client.get(path)
    assert resp.status_code == 200
    assert heading in resp.data
    assert b"never holds" in resp.data or b"never see" in resp.data


def test_terms_promise_no_fee_on_any_gift(client: FlaskClient) -> None:
    # The Terms once said both "a small fee on card gifts" and "no fee" (ADR 0019).
    page = client.get("/terms").get_data(as_text=True)
    assert "takes no cut of any gift" in page
    assert "fee on card gifts" not in page
    assert "Card gifts and the tip are on the website only" in page


def test_privacy_names_who_handles_data_and_for_how_long(client: FlaskClient) -> None:
    page = client.get("/privacy").get_data(as_text=True)
    for company in ("Render", "Neon", "Cloudflare", "Brevo", "Stripe", "GitHub"):
        assert f"<strong>{company}</strong>" in page
    # Error reports are off without SENTRY_DSN, so the policy doesn't mention them (#392).
    assert "Sentry" not in page
    assert "error report" not in page
    for words in ("90 days", "7 days", "the month you joined", "in <strong>Settings</strong>"):
        assert words in page
    assert "an empty account record stays, with no name or email" in page
    assert 'href="/support#delete-account"' in page


def test_privacy_names_sentry_while_error_reports_are_on(app: Flask, client: FlaskClient) -> None:
    # A DSN set in Render turns error reports on, so the policy follows it (#392).
    app.config["SENTRY_DSN"] = "https://key@o1.ingest.sentry.io/1"
    page = client.get("/privacy").get_data(as_text=True)
    assert "<strong>Sentry</strong> receives error reports." in page
    assert "a report with technical details goes to Sentry" in page
    assert "error reports: they age out on their own at Render, Neon, and Sentry" in page


def test_footer_links_legal_pages(client: FlaskClient) -> None:
    resp = client.get("/rules")
    assert b'href="/terms"' in resp.data
    assert b'href="/privacy"' in resp.data


def test_signup_links_terms_and_requires_agreement(client: FlaskClient) -> None:
    page = client.get("/signup")
    assert b'href="/terms"' in page.data
    resp = client.post(
        "/signup",
        data={
            "username": "newbie",
            "email": "newbie@example.com",
            "password": "s3cret-pass",
            "confirm": "s3cret-pass",
        },
    )
    assert resp.status_code == 200
    assert b"agree to the Terms and Privacy Policy" in resp.data
    assert db.session.scalar(select(func.count()).select_from(User)) == 0


def test_support_page_is_public(client: FlaskClient) -> None:
    resp = client.get("/support")
    assert resp.status_code == 200
    page = resp.get_data(as_text=True)
    assert 'href="mailto:support@yearnly.app"' in page
    for href in ("/rules", "/terms", "/privacy", "/reset"):
        assert f'href="{href}"' in page


def test_support_explains_deleting_an_account(client: FlaskClient) -> None:
    # Google Play's deletion link: the steps, a way to ask without the app, what's kept (#369).
    page = client.get("/support").get_data(as_text=True)
    assert '<h2 id="delete-account">Delete your Yearnly account</h2>' in page
    assert 'href="#delete-account"' in page
    assert 'href="mailto:support@yearnly.app?subject=Delete%20my%20account"' in page
    kept = "An empty account record stays as well, with no name or email"
    for words in ("<strong>Settings</strong>", "What's deleted:", "What's kept:", kept, "/privacy"):
        assert words in page


def test_footer_links_to_support(client: FlaskClient) -> None:
    assert 'href="/support">Support</a>' in client.get("/rules").get_data(as_text=True)
