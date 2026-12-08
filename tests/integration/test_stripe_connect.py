from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
import stripe
from flask import Flask
from flask.testing import FlaskClient

from app import stripe_pay
from app.extensions import db
from app.models import Post, PostKind, User
from tests.conftest import MakeUser, login_as

APP_UA = {"User-Agent": "Mozilla/5.0 (iPhone) YearnlyApp"}


@pytest.fixture
def stripe_on(app: Flask) -> None:
    app.config["STRIPE_SECRET_KEY"] = "sk_test_fake"  # noqa: S105 - test fixture


@pytest.fixture
def fake_client(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    fake = MagicMock()
    fake.v2.core.accounts.create.return_value = SimpleNamespace(id="acct_123")
    fake.v2.core.account_links.create.return_value = SimpleNamespace(
        url="https://connect.stripe.com/x"
    )
    fake.v1.accounts.login_links.create.return_value = SimpleNamespace(
        url="https://connect.stripe.com/express/x"
    )
    monkeypatch.setattr(stripe_pay, "client", lambda: fake)
    return fake


def account(charges: bool | None = True, payouts: bool | None = True) -> stripe.Account:
    # A real StripeObject, so a missing key behaves as it does in production.
    data: dict[str, object] = {"id": "acct_123"}
    if charges is not None:
        data["charges_enabled"] = charges
    if payouts is not None:
        data["payouts_enabled"] = payouts
    return stripe.Account.construct_from(data, "sk_test_fake")


def test_profile_hides_stripe_when_not_configured(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("alice"))
    assert b"Connect Stripe" not in client.get("/profile").data
    assert client.post("/stripe/connect").status_code == 404
    assert client.get("/stripe/connect/done").status_code == 404
    assert client.post("/stripe/dashboard").status_code == 404


@pytest.mark.usefixtures("stripe_on")
def test_connect_creates_account_and_redirects_to_stripe(
    client: FlaskClient, make_user: MakeUser, fake_client: MagicMock
) -> None:
    user = make_user("alice")
    login_as(client, user)
    fake_client.v1.accounts.retrieve.return_value = account(charges=False)
    assert b"Connect Stripe" in client.get("/profile").data
    resp = client.post("/stripe/connect")
    assert resp.status_code == 302
    assert resp.location == "https://connect.stripe.com/x"
    db.session.refresh(user)
    assert user.stripe_account_id == "acct_123"
    created = fake_client.v2.core.accounts.create.call_args.kwargs
    assert created["params"]["dashboard"] == "express"
    assert created["params"]["defaults"]["responsibilities"] == {
        "fees_collector": "stripe",
        "losses_collector": "stripe",
    }
    assert created["options"] == {"stripe_version": "2026-10-28.preview"}
    # The business questions are answered for the recipient (#98).
    merchant = created["params"]["configuration"]["merchant"]
    assert merchant["mcc"] == "7299"
    assert merchant["statement_descriptor"] == {"descriptor": "YEARNLY"}
    assert merchant["support"] == {"url": "http://localhost/u/alice"}
    profile = created["params"]["defaults"]["profile"]
    assert profile["business_url"] == "http://localhost/u/alice"
    assert "Nothing is sold" in profile["product_description"]
    assert created["params"]["identity"]["individual"] == {"email": "alice@example.com"}
    params = fake_client.v2.core.account_links.create.call_args.kwargs["params"]
    assert params["account"] == "acct_123"
    onboarding = params["use_case"]["account_onboarding"]
    assert onboarding["return_url"] == "http://localhost/stripe/connect/done"
    assert b"Finish Stripe setup" in client.get("/profile").data

    client.get("/stripe/connect/refresh")
    assert fake_client.v2.core.accounts.create.call_count == 1


@pytest.mark.usefixtures("stripe_on")
def test_connect_needs_verified_email(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("new", verified=False))
    assert client.post("/stripe/connect").location.endswith("/verify/pending")


@pytest.mark.usefixtures("stripe_on")
@pytest.mark.parametrize(
    ("acct", "ready", "message"),
    [
        (account(), True, b"Stripe is connected"),
        (account(charges=False), False, b"still needs a few details"),
        (account(payouts=False), False, b"still needs a few details"),
        (account(charges=None, payouts=None), False, b"still needs a few details"),
    ],
)
def test_return_from_stripe_records_readiness(
    client: FlaskClient,
    make_user: MakeUser,
    fake_client: MagicMock,
    acct: object,
    ready: bool,
    message: bytes,
) -> None:
    user = make_user("alice", stripe_account_id="acct_123")
    fake_client.v1.accounts.retrieve.return_value = acct
    login_as(client, user)
    resp = client.get("/stripe/connect/done", follow_redirects=True)
    assert message in resp.data
    db.session.refresh(user)
    assert user.stripe_ready is ready


@pytest.mark.usefixtures("stripe_on")
def test_return_without_account_is_not_ready(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("alice"))
    assert (
        b"still needs a few details"
        in client.get("/stripe/connect/done", follow_redirects=True).data
    )


@pytest.mark.usefixtures("stripe_on")
def test_dashboard_link_for_connected_recipient(
    client: FlaskClient, make_user: MakeUser, fake_client: MagicMock
) -> None:
    user = make_user("alice", stripe_account_id="acct_123", stripe_ready=True)
    login_as(client, user)
    assert b"Payouts and bank details" in client.get("/profile").data
    resp = client.post("/stripe/dashboard")
    assert resp.location == "https://connect.stripe.com/express/x"


@pytest.mark.usefixtures("stripe_on")
def test_dashboard_without_account_is_404(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("alice"))
    assert client.post("/stripe/dashboard").status_code == 404


@pytest.mark.usefixtures("stripe_on")
@pytest.mark.parametrize(
    ("method", "path", "fail"),
    [
        ("post", "/stripe/connect", "account_links"),
        ("get", "/stripe/connect/done", "retrieve"),
        ("post", "/stripe/dashboard", "login_links"),
    ],
)
def test_stripe_errors_are_explained(
    client: FlaskClient,
    make_user: MakeUser,
    fake_client: MagicMock,
    caplog: pytest.LogCaptureFixture,
    method: str,
    path: str,
    fail: str,
) -> None:
    error = stripe.APIConnectionError("down")
    targets = {
        "account_links": fake_client.v2.core.account_links.create,
        "retrieve": fake_client.v1.accounts.retrieve,
        "login_links": fake_client.v1.accounts.login_links.create,
    }
    targets[fail].side_effect = error
    login_as(client, make_user("alice", stripe_account_id="acct_123"))
    resp = getattr(client, method)(path, follow_redirects=True)
    assert b"Stripe isn&#39;t answering" in resp.data
    assert "Stripe" in caplog.text


def test_stripe_only_recipient_can_post_and_be_paid(
    client: FlaskClient, make_user: MakeUser
) -> None:
    user: User = make_user("alice", stripe_ready=True)
    assert user.can_be_paid and not user.has_payment_handle
    login_as(client, user)
    assert client.get("/posts/new").status_code == 200
    post = Post(user=user, kind=PostKind.NEED, title="Rent", body="Short on rent.", goal_cents=5000)
    db.session.add(post)
    db.session.commit()
    assert not make_user("bob").can_be_paid


@pytest.mark.usefixtures("stripe_on")
def test_profile_rechecks_a_pending_account(
    client: FlaskClient,
    make_user: MakeUser,
    fake_client: MagicMock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    user = make_user("alice", stripe_account_id="acct_123")
    login_as(client, user)
    fake_client.v1.accounts.retrieve.return_value = account()
    assert b"Payouts and bank details" in client.get("/profile").data
    db.session.refresh(user)
    assert user.stripe_ready is True
    client.get("/profile")
    assert fake_client.v1.accounts.retrieve.call_count == 1
    user.stripe_ready = False
    db.session.commit()
    fake_client.v1.accounts.retrieve.side_effect = stripe.APIConnectionError("down")
    assert client.get("/profile").status_code == 200
    assert "Stripe status check failed" in caplog.text


@pytest.mark.usefixtures("stripe_on")
def test_refresh_link_never_creates_an_account(
    client: FlaskClient, make_user: MakeUser, fake_client: MagicMock
) -> None:
    # A plain GET, so another site could send someone here (#167).
    login_as(client, make_user("alice"))
    resp = client.get("/stripe/connect/refresh")
    assert resp.location.endswith("/profile")
    fake_client.v2.core.accounts.create.assert_not_called()
    fake_client.v2.core.account_links.create.assert_not_called()


def test_refresh_is_404_without_stripe(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("alice", stripe_account_id="acct_1"))
    assert client.get("/stripe/connect/refresh").status_code == 404


@pytest.mark.usefixtures("stripe_on")
def test_payout_setup_is_web_only(
    client: FlaskClient, make_user: MakeUser, fake_client: MagicMock
) -> None:
    # Like card gifts, payout setup stays out of the apps (ADR 0022, #358).
    login_as(client, make_user("alice", stripe_account_id="acct_123"))
    fake_client.v1.accounts.retrieve.return_value = account(charges=False)
    settings = client.get("/profile", headers=APP_UA).get_data(as_text=True)
    assert "Card and Apple Pay gifts" not in settings
    fake_client.v1.accounts.retrieve.assert_not_called()
    assert client.post("/stripe/connect", headers=APP_UA).status_code == 404
    assert client.get("/stripe/connect/refresh", headers=APP_UA).status_code == 404
    assert client.get("/stripe/connect/done", headers=APP_UA).status_code == 404
    assert client.post("/stripe/dashboard", headers=APP_UA).status_code == 404
    fake_client.v2.core.accounts.create.assert_not_called()
    fake_client.v2.core.account_links.create.assert_not_called()
    fake_client.v1.accounts.login_links.create.assert_not_called()
    # The web is unchanged.
    assert "Card and Apple Pay gifts" in client.get("/profile").get_data(as_text=True)
    assert client.post("/stripe/dashboard").status_code == 302


@pytest.mark.usefixtures("stripe_on")
def test_posting_with_no_way_to_be_paid_asks_for_a_handle_in_the_app(
    client: FlaskClient, make_user: MakeUser
) -> None:
    login_as(client, make_user("alice"))
    in_app = client.get("/posts/new", headers=APP_UA, follow_redirects=True)
    page = in_app.get_data(as_text=True)
    assert "Add a Cash App, Venmo, or PayPal handle so people can pay you." in page
    assert "Connect Stripe" not in page
    on_web = client.get("/posts/new", follow_redirects=True).get_data(as_text=True)
    assert "Connect Stripe or add a Cash App, Venmo, or PayPal handle" in on_web
