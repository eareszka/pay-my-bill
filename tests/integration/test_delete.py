import logging
from datetime import timedelta
from unittest.mock import MagicMock

import pytest
from click.testing import Result
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import func, select

from app import photos
from app.extensions import db
from app.models import (
    AdminAction,
    Donation,
    DonationStatus,
    LoginAttempt,
    PaymentMethod,
    PhotoDelete,
    Post,
    PostKind,
    PostStatus,
    User,
    utcnow,
)
from tests.conftest import PASSWORD, MakeUser, login_as


@pytest.fixture
def poster(make_user: MakeUser) -> User:
    return make_user("maria_g", city="Tampa", state="FL", venmo_handle="@maria-g")


@pytest.fixture
def donor(make_user: MakeUser) -> User:
    return make_user("dev_tom")


def add_post(owner: User, title: str = "Rent") -> Post:
    post = Post(
        user=owner, kind=PostKind.NEED, title=title, body="Short on rent.", goal_cents=9_000
    )
    db.session.add(post)
    db.session.commit()
    return post


def add_gift(post: Post, donor: User, status: DonationStatus) -> Donation:
    gift = Donation(
        post=post, donor=donor, amount_cents=2_000, method=PaymentMethod.VENMO, status=status
    )
    db.session.add(gift)
    db.session.commit()
    return gift


def count(model: type) -> int:
    return db.session.scalar(select(func.count()).select_from(model)) or 0


def test_owner_sees_inline_delete_confirm(client: FlaskClient, poster: User) -> None:
    post = add_post(poster)
    login_as(client, poster)
    page = client.get(f"/posts/{post.id}").get_data(as_text=True)
    assert f'href="/posts/{post.id}?delete=1#delete"><svg' in page
    assert "Delete post</a>" in page
    assert "Yes, delete" not in page
    page = client.get(f"/posts/{post.id}?delete=1").get_data(as_text=True)
    assert "Delete this post?</strong> It's removed for good." in page
    assert f'action="/posts/{post.id}/delete"' in page


def test_others_see_no_delete(client: FlaskClient, poster: User, donor: User) -> None:
    post = add_post(poster)
    login_as(client, donor)
    page = client.get(f"/posts/{post.id}?delete=1").get_data(as_text=True)
    assert "Delete post" not in page
    assert "Yes, delete" not in page


def test_delete_post_without_gifts(client: FlaskClient, poster: User) -> None:
    post_id = add_post(poster).id
    login_as(client, poster)
    assert client.post(f"/posts/{post_id}/delete").location == "/feed"
    assert count(Post) == 0
    assert client.get(f"/posts/{post_id}").status_code == 404


def test_pending_gift_keeps_donor_record(client: FlaskClient, poster: User, donor: User) -> None:
    post = add_post(poster)
    gift = add_gift(post, donor, DonationStatus.PENDING)
    login_as(client, poster)
    client.post(f"/posts/{post.id}/delete")
    assert (post.title, post.status) == ("Deleted post", PostStatus.CLOSED)
    assert gift.status is DonationStatus.PENDING
    assert count(Donation) == 1


@pytest.mark.parametrize("status", [PostStatus.REMOVED, PostStatus.FUNDED])
def test_delete_keeps_moderation_and_funded_status(
    client: FlaskClient, poster: User, donor: User, status: PostStatus
) -> None:
    post = add_post(poster)
    add_gift(post, donor, DonationStatus.CONFIRMED)
    post.status = status
    db.session.commit()
    login_as(client, poster)
    client.post(f"/posts/{post.id}/delete")
    assert post.title == "Deleted post"
    assert post.status is status


def test_deleted_post_hides_delete_control(client: FlaskClient, poster: User, donor: User) -> None:
    post = add_post(poster)
    add_gift(post, donor, DonationStatus.CONFIRMED)
    login_as(client, poster)
    client.post(f"/posts/{post.id}/delete")
    assert "Delete post" not in client.get(f"/posts/{post.id}").get_data(as_text=True)


def test_delete_post_with_confirmed_gifts_keeps_credit(
    client: FlaskClient, poster: User, donor: User
) -> None:
    post = add_post(poster)
    add_gift(post, donor, DonationStatus.CONFIRMED)
    login_as(client, poster)
    page = client.get(f"/posts/{post.id}?delete=1").get_data(as_text=True)
    assert "people who chipped in keep credit for their gifts" in page
    client.post(f"/posts/{post.id}/delete")
    assert (post.title, post.body, post.status) == (
        "Deleted post",
        "The poster deleted this post.",
        PostStatus.CLOSED,
    )
    assert post.raised_cents == 2_000
    assert "Short on rent." not in client.get(f"/posts/{post.id}").get_data(as_text=True)


@pytest.mark.parametrize("who", ["donor", "nobody"])
def test_only_owner_can_delete_post(
    client: FlaskClient, poster: User, donor: User, who: str
) -> None:
    post = add_post(poster)
    if who == "donor":
        login_as(client, donor)
        assert client.post(f"/posts/{post.id}/delete").status_code == 404
        assert client.post(f"/posts/{2**31}/delete").status_code == 404
    else:
        assert client.post(f"/posts/{post.id}/delete").location.startswith("/login")
    assert count(Post) == 1


def test_account_delete_asks_for_password(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    page = client.get("/profile").get_data(as_text=True)
    assert 'href="/profile?delete=1#delete"' in page and "Delete account" in page
    assert "Your password" not in page
    page = client.get("/profile?delete=1").get_data(as_text=True)
    assert "People who chipped in keep credit for gifts you confirmed." in page
    assert 'action="/account/delete"' in page


def test_wrong_password_keeps_account(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    resp = client.post("/account/delete", data={"password": "wrong-password"})
    assert resp.status_code == 400
    assert "That password isn&#39;t right." in resp.get_data(as_text=True)
    assert poster.username == "maria_g"


def test_delete_account_anonymizes_and_logs_out(
    client: FlaskClient, poster: User, donor: User
) -> None:
    plain = add_post(poster, "Plain")
    funded = add_post(poster, "Funded")
    add_gift(funded, donor, DonationStatus.CONFIRMED)
    plain_id, poster_id = plain.id, poster.id
    login_as(client, poster)
    resp = client.post("/account/delete", data={"password": PASSWORD})
    assert resp.location == "/feed"
    user = db.session.get(User, poster_id)
    assert user is not None
    assert user.username == f"deleted-{poster_id}"
    assert user.email == f"deleted-{poster_id}@deleted.invalid"
    assert not any(
        (user.email_verified_at, user.city, user.state, user.venmo_handle, user.cashapp_handle)
    )
    assert db.session.get(Post, plain_id) is None
    assert funded.title == "Deleted post"
    assert funded.raised_cents == 2_000
    assert client.get("/u/maria_g").status_code == 404
    assert client.get("/profile").location.startswith("/login")
    login = client.post("/login", data={"identifier": "maria_g", "password": PASSWORD})
    assert "Wrong username, email, or password." in login.get_data(as_text=True)


def test_deleted_account_sessions_end(
    client: FlaskClient, poster: User, make_user: MakeUser
) -> None:
    other_device = client.application.test_client()
    login_as(client, poster)
    client.post("/account/delete", data={"password": PASSWORD})
    login_as(other_device, poster)
    assert other_device.get("/profile").location.startswith("/login")


def test_delete_account_is_rate_limited(client: FlaskClient, poster: User) -> None:
    login_as(client, poster)
    for _ in range(6):
        client.post("/account/delete", data={"password": "wrong-password"})
    resp = client.post("/account/delete", data={"password": PASSWORD})
    assert "Too many failed attempts." in resp.get_data(as_text=True)
    assert poster.username == "maria_g"


def test_delete_account_clears_login_history(client: FlaskClient, poster: User) -> None:
    # Reset and verify rows name the account too, so they go with it (#169).
    named = {
        "maria_g",
        "maria_g@example.com",
        "reset:maria_g@example.com",
        f"reset-sent:{poster.id}",
        f"verify:{poster.id}",
    }
    for identifier in [*named, "someone_else"]:
        db.session.add(LoginAttempt(identifier=identifier, ip="1.2.3.4", succeeded=False))
    db.session.commit()
    login_as(client, poster)
    client.post("/account/delete", data={"password": PASSWORD})
    identifiers = set(db.session.scalars(select(LoginAttempt.identifier)))
    assert not identifiers & named
    assert "someone_else" in identifiers


def test_delete_account_drops_admin(client: FlaskClient, make_user: MakeUser) -> None:
    # Admin notices would keep going to the deleted account's placeholder address (#360).
    admin = make_user("boss", is_admin=True)
    login_as(client, admin)
    client.post("/account/delete", data={"password": PASSWORD})
    db.session.refresh(admin)
    assert admin.is_deleted
    assert not admin.is_admin


def test_reminders_skip_deleted_posters(
    client: FlaskClient, poster: User, donor: User, caplog: pytest.LogCaptureFixture
) -> None:
    post = add_post(poster)
    gift = add_gift(post, donor, DonationStatus.PENDING)
    gift.created_at = gift.created_at - timedelta(days=4)
    db.session.commit()
    login_as(client, poster)
    client.post("/account/delete", data={"password": PASSWORD})
    with caplog.at_level(logging.INFO):
        result = client.application.test_cli_runner().invoke(args=["gifts", "remind"])
    assert result.output == "Reminder emails sent: 0\n"
    assert "deleted.invalid" not in caplog.text


KEY = "posts/" + "a" * 32 + ".webp"
OTHER_KEY = "posts/" + "f" * 32 + ".webp"


def delete_by_email(app: Flask, email: str, answer: str = "y") -> Result:
    args = ["admin", "delete-account", email]
    return app.test_cli_runner().invoke(args=args, input=f"{answer}\n")


def test_admin_deletes_an_account_on_request(app: Flask, poster: User, donor: User) -> None:
    plain = add_post(poster, "Plain")
    funded = add_post(poster, "Funded")
    funded.photo_key = KEY
    add_gift(funded, donor, DonationStatus.CONFIRMED)
    plain_id, poster_id = plain.id, poster.id
    result = delete_by_email(app, " Maria_G@Example.com ")
    assert result.exit_code == 0, result.output
    assert f"The account is now deleted-{poster_id}." in result.output
    assert "Photos still in storage: 1. The daily job deletes them." in result.output
    # No admin was deleted, so there's no warning, though this test has none at all.
    assert "no admins are left" not in result.output
    db.session.expire_all()
    user = db.session.get(User, poster_id)
    assert user is not None and user.is_deleted
    assert not any((user.city, user.state, user.venmo_handle))
    assert db.session.get(Post, plain_id) is None
    assert (funded.title, funded.raised_cents) == ("Deleted post", 2_000)
    # Without the bucket here, the photo waits for the daily job instead of staying public.
    assert db.session.scalars(select(PhotoDelete.key)).all() == [KEY]
    # The log names the account by id, so its old username goes with it.
    log = db.session.scalars(select(AdminAction)).one()
    assert (log.action, log.target) == ("delete account on request", f"user {poster_id}")


def test_deleting_the_last_admin_on_request_warns(app: Flask, make_user: MakeUser) -> None:
    # Deleting takes admin away (#360), so the command says when nobody is left for /admin.
    make_user("boss", is_admin=True)
    result = delete_by_email(app, "boss@example.com")
    assert result.exit_code == 0, result.output
    assert "Warning: no admins are left, so nobody can open /admin." in result.output


def test_deleting_an_admin_while_another_remains_does_not_warn(
    app: Flask, make_user: MakeUser
) -> None:
    make_user("boss", is_admin=True)
    make_user("deputy", is_admin=True)
    result = delete_by_email(app, "boss@example.com")
    assert result.exit_code == 0, result.output
    assert "no admins are left" not in result.output


def use_bucket(app: Flask) -> MagicMock:
    bucket = MagicMock()
    app.extensions["photo_store"] = photos.R2Store(bucket, "b", "https://p.example.com")
    app.config["R2_BUCKET"] = "b"
    return bucket


def test_delete_by_email_deletes_photos_when_it_has_the_bucket(app: Flask, poster: User) -> None:
    post = add_post(poster)
    post.photo_key = KEY
    # Another account's photo, stuck in the queue: the daily job's, not this command's.
    db.session.add(PhotoDelete(key=OTHER_KEY))
    db.session.commit()
    bucket = use_bucket(app)
    result = delete_by_email(app, "maria_g@example.com")
    assert result.exit_code == 0, result.output
    bucket.delete_object.assert_called_once_with(Bucket="b", Key=KEY)
    assert db.session.scalars(select(PhotoDelete.key)).all() == [OTHER_KEY]
    assert "Photos still in storage" not in result.output


def test_delete_by_email_says_when_photos_stay(app: Flask, poster: User) -> None:
    post = add_post(poster)
    post.photo_key = KEY
    db.session.commit()
    use_bucket(app).delete_object.side_effect = RuntimeError("R2 is down")
    result = delete_by_email(app, "maria_g@example.com")
    assert result.exit_code == 0, result.output
    assert "Photos still in storage: 1. The daily job deletes them." in result.output
    assert db.session.scalars(select(PhotoDelete.key)).all() == [KEY]


def test_delete_by_email_asks_first(app: Flask, poster: User) -> None:
    poster.banned_at = utcnow()
    db.session.commit()
    result = delete_by_email(app, "maria_g@example.com", answer="n")
    assert result.exit_code == 1
    assert "Delete maria_g for good? It's banned, so this frees its email" in result.output
    db.session.expire_all()
    assert poster.username == "maria_g"


def test_delete_by_email_needs_an_account(app: Flask) -> None:
    result = delete_by_email(app, "nobody@example.com")
    assert result.exit_code == 1
    assert "No account uses nobody@example.com." in result.output
