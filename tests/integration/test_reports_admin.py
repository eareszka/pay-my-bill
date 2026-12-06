import smtplib
from datetime import timedelta
from unittest.mock import patch

import pytest
from flask import Flask, g
from flask.testing import FlaskClient
from sqlalchemy import select

from app.extensions import db
from app.models import (
    DELETED_EMAIL_DOMAIN,
    Post,
    PostKind,
    PostStatus,
    Report,
    ReportReason,
    User,
    as_utc,
    utcnow,
)
from tests.conftest import PASSWORD, MakeUser, login_as, with_photo


def make_post(user: User, status: PostStatus = PostStatus.OPEN, **fields: object) -> Post:
    post = Post(
        user=user,
        kind=PostKind.NEED,
        title="Help with rent",
        body="Short on rent this month.",
        goal_cents=10_000,
        status=status,
        **fields,
    )
    db.session.add(post)
    db.session.commit()
    return post


@pytest.fixture
def admin(make_user: MakeUser) -> User:
    return make_user("boss", is_admin=True)


def open_reports() -> list[Report]:
    return list(db.session.scalars(select(Report).where(Report.resolved_at.is_(None))))


def test_report_a_post_notifies_admins(
    client: FlaskClient, make_user: MakeUser, admin: User, caplog: pytest.LogCaptureFixture
) -> None:
    post = make_post(make_user("poster"))
    login_as(client, make_user("bob"))
    page = client.get(f"/posts/{post.id}")
    assert f'href="/report/post/{post.id}"'.encode() in page.data
    form = client.get(f"/report/post/{post.id}").get_data(as_text=True)
    assert "Scam or false story" in form
    # A detail screen (#324): Back returns to the post.
    assert f'class="back-pill" href="/posts/{post.id}"' in form

    resp = client.post(f"/report/post/{post.id}", data={"reason": "scam", "details": "Fake"})
    assert resp.status_code == 302
    (report,) = open_reports()
    assert (report.post_id, report.reason, report.details) == (post.id, ReportReason.SCAM, "Fake")
    assert "New report on Yearnly" in caplog.text
    assert "boss@example.com" in caplog.text

    client.post(f"/report/post/{post.id}", data={"reason": "spam"})
    assert len(open_reports()) == 1


def test_report_needs_a_reason(client: FlaskClient, make_user: MakeUser) -> None:
    post = make_post(make_user("poster"))
    login_as(client, make_user("bob"))
    resp = client.post(f"/report/post/{post.id}", data={})
    assert resp.status_code == 200
    assert b"Choose a reason." in resp.data
    assert open_reports() == []


def test_cant_report_own_post_or_hidden_or_missing(
    client: FlaskClient, make_user: MakeUser
) -> None:
    poster = make_user("poster")
    post = make_post(poster)
    hidden = make_post(make_user("other"), PostStatus.PENDING_REVIEW)
    login_as(client, poster)
    assert b"Report this post" not in client.get(f"/posts/{post.id}").data
    assert client.get(f"/report/post/{post.id}").status_code == 404
    assert client.get(f"/report/post/{hidden.id}").status_code == 404
    assert client.get("/report/post/99999").status_code == 404
    assert client.get("/report/post/99999999999").status_code == 404


def test_report_needs_a_verified_account(client: FlaskClient, make_user: MakeUser) -> None:
    post = make_post(make_user("poster"))
    login_as(client, make_user("new", verified=False))
    resp = client.post(f"/report/post/{post.id}", data={"reason": "scam"})
    assert resp.location.endswith("/verify/pending")


def test_report_a_user(client: FlaskClient, make_user: MakeUser, admin: User) -> None:
    target = make_user("creep")
    me = make_user("bob")
    login_as(client, me)
    assert b'href="/report/user/creep"' in client.get("/u/creep").data
    form = client.get("/report/user/creep").get_data(as_text=True)
    assert 'class="back-pill" href="/u/creep"' in form
    assert '<span class="back-label">creep</span>' in form
    client.post("/report/user/creep", data={"reason": "harassment"})
    (report,) = open_reports()
    assert report.user_id == target.id
    assert b"Report bob" not in client.get("/u/bob").data
    assert client.get("/report/user/bob").status_code == 404
    assert client.get("/report/user/nobody").status_code == 404


def test_admin_queue_is_hidden_from_others(client: FlaskClient, make_user: MakeUser) -> None:
    login_as(client, make_user("bob"))
    assert client.get("/admin").status_code == 404
    assert client.post("/admin/reports/1/dismiss").status_code == 404
    assert b'href="/admin"' not in client.get("/feed").data


def test_admin_approves_a_flagged_post_and_its_clock_restarts(
    client: FlaskClient, make_user: MakeUser, admin: User
) -> None:
    post = make_post(
        make_user("poster"), PostStatus.PENDING_REVIEW, created_at=utcnow() - timedelta(days=25)
    )
    login_as(client, admin)
    queue = client.get("/admin")
    assert b'href="/admin"' in queue.data
    assert b"Waiting for review (1)" in queue.data
    client.post(f"/admin/posts/{post.id}/approve")
    db.session.refresh(post)
    assert post.status == PostStatus.OPEN
    assert as_utc(post.created_at) > utcnow() - timedelta(minutes=1)
    assert post.is_open
    client.post(f"/admin/posts/{post.id}/approve")
    assert post.status == PostStatus.OPEN


def test_admin_removes_a_reported_post(
    client: FlaskClient, make_user: MakeUser, admin: User
) -> None:
    post = make_post(make_user("poster"))
    bob = make_user("bob")
    db.session.add(Report(reporter=bob, post=post, reason=ReportReason.SCAM))
    db.session.commit()
    login_as(client, admin)
    queue = client.get("/admin")
    assert b"Open reports (1)" in queue.data
    assert b"Remove post" in queue.data
    client.post(f"/admin/posts/{post.id}/remove")
    db.session.refresh(post)
    assert post.status == PostStatus.REMOVED
    assert open_reports() == []
    assert b"Remove post" not in client.get("/admin").data
    assert client.post("/admin/posts/99999/remove").status_code == 404


def test_admin_bans_a_user(client: FlaskClient, make_user: MakeUser, admin: User) -> None:
    creep = make_user("creep")
    open_post = make_post(creep)
    flagged = make_post(creep, PostStatus.PENDING_REVIEW)
    closed = make_post(creep, PostStatus.CLOSED)
    db.session.add_all(
        [
            Report(reporter=admin, user=creep, reason=ReportReason.HARASSMENT),
            Report(reporter=admin, post=open_post, reason=ReportReason.SCAM),
        ]
    )
    db.session.commit()
    login_as(client, admin)
    assert b"Ban creep" in client.get("/admin").data
    client.post(f"/admin/users/{creep.id}/ban")
    db.session.refresh(creep)
    assert creep.is_banned
    assert [p.status for p in (open_post, flagged, closed)] == [
        PostStatus.REMOVED,
        PostStatus.REMOVED,
        PostStatus.REMOVED,
    ]
    assert open_reports() == []
    assert client.post(f"/admin/users/{admin.id}/ban").status_code == 404
    assert client.post("/admin/users/99999/ban").status_code == 404


def test_banned_user_is_logged_out_and_cant_log_in(
    client: FlaskClient, make_user: MakeUser
) -> None:
    creep = make_user("creep")
    login_as(client, creep)
    creep.banned_at = utcnow()
    db.session.commit()
    assert client.get("/profile").status_code == 302
    right = client.post("/login", data={"identifier": "creep", "password": PASSWORD})
    wrong = client.post("/login", data={"identifier": "creep", "password": "not-it"})
    # Same reply either way, so it never confirms a guessed password.
    assert right.status_code == wrong.status_code == 200
    for resp in (right, wrong):
        assert b"Wrong username, email, or password." in resp.data
        assert b"suspended" not in resp.data
    assert client.get("/profile").status_code == 302


def test_admin_dismisses_a_report(client: FlaskClient, make_user: MakeUser, admin: User) -> None:
    creep = make_user("creep")
    report = Report(reporter=admin, user=creep, reason=ReportReason.OTHER, details="Odd")
    db.session.add(report)
    db.session.commit()
    login_as(client, admin)
    queue = client.get("/admin")
    assert b"Odd" in queue.data
    assert b"Ban creep" in queue.data
    client.post(f"/admin/reports/{report.id}/dismiss")
    db.session.refresh(report)
    assert report.resolution == "dismissed"
    assert b"No open reports." in client.get("/admin").data


def test_admin_actions_need_csrf(make_user: MakeUser, app: Flask) -> None:
    admin = make_user("boss", is_admin=True)
    report = Report(reporter=admin, user=make_user("creep"), reason=ReportReason.SPAM)
    db.session.add(report)
    db.session.commit()
    app.config["WTF_CSRF_ENABLED"] = True
    client = app.test_client()
    login_as(client, admin)
    client.post(f"/admin/reports/{report.id}/dismiss")
    db.session.refresh(report)
    assert report.resolved_at is None


def test_flagged_post_notifies_admins(
    client: FlaskClient, make_user: MakeUser, admin: User, caplog: pytest.LogCaptureFixture
) -> None:
    login_as(client, make_user("poster", cashapp_handle="poster1", rules_accepted_at=utcnow()))
    client.post(
        "/posts/new",
        data=with_photo(
            {
                "kind": "want",
                "category": "bills",
                "title": "Seed money for my startup",
                "body": "Help me launch my business.",
                "goal": "500",
            }
        ),
    )
    assert "A post is waiting for review" in caplog.text


def test_admin_email_failure_is_logged(
    client: FlaskClient, make_user: MakeUser, admin: User, caplog: pytest.LogCaptureFixture
) -> None:
    make_user("creep")
    login_as(client, make_user("bob"))
    with patch("app.mail.send_email", side_effect=smtplib.SMTPException("down")):
        resp = client.post("/report/user/creep", data={"reason": "spam"})
    assert resp.status_code == 302
    assert "Could not send" in caplog.text


def test_grant_command(app: Flask, make_user: MakeUser) -> None:
    user = make_user("emery")
    runner = app.test_cli_runner()
    result = runner.invoke(args=["admin", "grant", "Emery@Example.com"])
    assert result.exit_code == 0
    assert "emery is now an admin." in result.output
    db.session.refresh(user)
    assert user.is_admin
    missing = runner.invoke(args=["admin", "grant", "nobody@example.com"])
    assert missing.exit_code != 0
    assert "No account uses" in missing.output


def deleted_admin(make_user: MakeUser) -> User:
    # As accounts deleted before #360 were left: scrubbed, but still flagged.
    user = make_user("gone", is_admin=True)
    user.email = f"deleted-{user.id}{DELETED_EMAIL_DOMAIN}"
    db.session.commit()
    return user


def test_admin_notices_skip_banned_and_deleted_admins(
    make_user: MakeUser, admin: User, caplog: pytest.LogCaptureFixture
) -> None:
    from app.routes.admin import notify_admins

    deleted_admin(make_user)
    make_user("banned", is_admin=True, banned_at=utcnow())
    notify_admins("New report on Yearnly", "Someone reported a post.")
    assert "boss@example.com" in caplog.text
    assert DELETED_EMAIL_DOMAIN not in caplog.text
    assert "banned@example.com" not in caplog.text


def test_grant_refuses_banned_and_deleted_accounts(app: Flask, make_user: MakeUser) -> None:
    gone = deleted_admin(make_user)
    gone.is_admin = False
    make_user("banned", banned_at=utcnow())
    runner = app.test_cli_runner()
    for email in (gone.email, "banned@example.com"):
        result = runner.invoke(args=["admin", "grant", email])
        assert result.exit_code != 0
        assert "banned or deleted" in result.output
    assert db.session.scalar(select(User.id).where(User.is_admin.is_(True))) is None


def test_a_ban_hides_the_user_everywhere(
    client: FlaskClient, make_user: MakeUser, admin: User
) -> None:
    from app.leaderboard import Period, Scope, rank
    from app.rewards import confirmed_gifts
    from tests.integration.test_leaders import give, person

    creep = person(make_user, "creep")
    donor = person(make_user, "donor")
    give(donor, creep)  # creep was helped
    give(creep, person(make_user, "someone"))  # creep helped someone
    assert {r.user.username for r in rank(Scope.GLOBAL, Period.ALL, None)} == {"donor", "creep"}
    assert client.get("/u/creep").status_code == 200
    # Requests in the fixture's app context share g, so forget the visitor.
    g.pop("_login_user", None)

    login_as(client, admin)
    client.post(f"/admin/users/{creep.id}/ban")
    # Off the boards as a donor, and gifts to them no longer count.
    assert [r.user.username for r in rank(Scope.GLOBAL, Period.ALL, None)] == []
    assert confirmed_gifts(donor) == []
    assert all(p.status == PostStatus.REMOVED for p in creep.posts)
    # Only admins can still open the profile.
    assert client.get("/u/creep").status_code == 200
    client.post("/logout")
    g.pop("_login_user", None)
    assert client.get("/u/creep").status_code == 404


def test_a_banned_user_cannot_be_reported(client: FlaskClient, make_user: MakeUser) -> None:
    creep = make_user("creep", banned_at=utcnow())
    login_as(client, make_user("alice"))
    assert client.get(f"/report/user/{creep.username}").status_code == 404


def test_admin_actions_are_logged_and_shown(
    client: FlaskClient, make_user: MakeUser, admin: User
) -> None:
    from app.models import AdminAction

    creep = make_user("creep")
    flagged = make_post(creep, PostStatus.PENDING_REVIEW)
    flagged.title = "Seed money"
    spam = make_post(make_user("spammer"))
    report = Report(reporter=admin, user=make_user("odd_one"), reason=ReportReason.OTHER)
    db.session.add(report)
    db.session.commit()
    login_as(client, admin)
    assert b"No admin actions yet." in client.get("/admin").data
    client.post(f"/admin/posts/{flagged.id}/approve")
    client.post(f"/admin/posts/{spam.id}/remove")
    client.post(f"/admin/reports/{report.id}/dismiss")
    client.post(f"/admin/users/{creep.id}/ban")
    logged = [(a.admin_id, a.action) for a in db.session.scalars(select(AdminAction))]
    assert logged == [
        (admin.id, "approve"),
        (admin.id, "remove post"),
        (admin.id, "dismiss report"),
        (admin.id, "ban"),
    ]
    page = client.get("/admin").get_data(as_text=True)
    assert f"boss · approve · post {flagged.id} by creep: Seed money" in page
    assert f"boss · dismiss report · report {report.id} on user odd_one" in page
    assert "boss · ban · user creep" in page


def test_huge_ids_are_404(client: FlaskClient, admin: User) -> None:
    login_as(client, admin)
    for path in ("/admin/posts/99999999999/remove", "/admin/users/99999999999/ban"):
        assert client.post(path).status_code == 404
    assert client.post("/admin/reports/99999999999/dismiss").status_code == 404
    assert client.post("/admin/reports/1/dismiss").status_code == 404


def test_grant_and_revoke_commands(app: Flask, make_user: MakeUser) -> None:
    from app.models import AdminAction

    user = make_user("helper")
    runner = app.test_cli_runner()
    assert "is now an admin" in runner.invoke(args=["admin", "grant", "Helper@Example.com"]).output
    assert user.is_admin
    revoked = runner.invoke(args=["admin", "revoke", "helper@example.com"])
    assert "no longer an admin" in revoked.output
    assert "no admins are left" in revoked.output
    assert not user.is_admin
    assert "isn't an admin" in runner.invoke(args=["admin", "revoke", "helper@example.com"]).output
    assert "No account uses" in runner.invoke(args=["admin", "revoke", "nobody@example.com"]).output
    logged = [(a.admin_id, a.action, a.target) for a in db.session.scalars(select(AdminAction))]
    assert logged == [(None, "grant admin", "user helper"), (None, "revoke admin", "user helper")]


def test_reports_are_limited_per_day(client: FlaskClient, make_user: MakeUser, admin: User) -> None:
    from app.routes.reports import MAX_REPORTS_PER_DAY, REPORT_WINDOW

    posts = [make_post(make_user(f"poster{n}")) for n in range(MAX_REPORTS_PER_DAY + 1)]
    login_as(client, make_user("bob"))
    for post in posts[:-1]:
        client.post(f"/report/post/{post.id}", data={"reason": "spam"})
    resp = client.post(
        f"/report/post/{posts[-1].id}", data={"reason": "spam"}, follow_redirects=True
    )
    assert f"sent {MAX_REPORTS_PER_DAY} reports today. Try again tomorrow." in resp.get_data(
        as_text=True
    )
    assert len(open_reports()) == MAX_REPORTS_PER_DAY
    # A day later there's room again.
    for report in open_reports():
        report.created_at = utcnow() - REPORT_WINDOW - timedelta(minutes=1)
    db.session.commit()
    client.post(f"/report/post/{posts[-1].id}", data={"reason": "spam"})
    assert len(open_reports()) == MAX_REPORTS_PER_DAY + 1


def test_admins_get_one_report_email_an_hour(
    client: FlaskClient, make_user: MakeUser, admin: User, caplog: pytest.LogCaptureFixture
) -> None:
    from app.models import LoginAttempt

    # Eight reports from eight accounts, 50 minutes apart: a steady trickle must not
    # silence the emails, so they go out on the 1st, 3rd, 5th and 7th.
    sent = []
    for n in range(8):
        post = make_post(make_user(f"poster{n}"))
        login_as(client, make_user(f"reporter{n}"))
        before = caplog.text.count("New report on Yearnly")
        client.post(f"/report/post/{post.id}", data={"reason": "spam"})
        sent.append(caplog.text.count("New report on Yearnly") - before)
        for row in [*open_reports(), *db.session.scalars(select(LoginAttempt))]:
            row.created_at -= timedelta(minutes=50)
        db.session.commit()
    assert sent == [1, 0, 1, 0, 1, 0, 1, 0]
    assert "wait in the queue" in caplog.text


def test_a_login_typed_as_the_marker_cannot_silence_report_emails(
    app: Flask,
    client: FlaskClient,
    make_user: MakeUser,
    admin: User,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from app.routes.reports import REPORT_EMAIL_IDENTIFIER

    # Logged out, someone fails a login as the marker before each report (#175).
    app.test_client().post("/login", data={"identifier": REPORT_EMAIL_IDENTIFIER, "password": "x"})
    # Requests in the fixture's app context share g, so forget that visitor.
    g.pop("_login_user", None)
    post = make_post(make_user("poster"))
    login_as(client, make_user("bob"))
    client.post(f"/report/post/{post.id}", data={"reason": "spam"})
    assert caplog.text.count("New report on Yearnly") == 1


def test_dismissing_a_post_report_logs_the_post(
    client: FlaskClient, make_user: MakeUser, admin: User
) -> None:
    from app.models import AdminAction

    post = make_post(make_user("maria_g"))
    report = Report(reporter=admin, post=post, reason=ReportReason.OTHER)
    db.session.add(report)
    db.session.commit()
    login_as(client, admin)
    client.post(f"/admin/reports/{report.id}/dismiss")
    action = db.session.scalars(select(AdminAction)).one()
    assert action.target == f"report {report.id} on post {post.id} by maria_g: {post.title}"


def test_queue_shows_reaction_counts_even_on_deleted_posts(
    client: FlaskClient, make_user: MakeUser
) -> None:
    from app.models import Reaction, ReactionKind, Report, ReportReason

    admin = make_user("boss", is_admin=True)
    poster = make_user("maria_g")
    fans = [make_user(f"fan{i}") for i in range(3)]
    gone = Post(user=poster, kind=PostKind.NEED, title="Old", body="Old post.", goal_cents=5_000)
    gone.status = PostStatus.REMOVED
    db.session.add(gone)
    db.session.flush()
    for fan, kind in zip(
        fans, [ReactionKind.HMM, ReactionKind.HMM, ReactionKind.KUDOS], strict=True
    ):
        db.session.add(Reaction(post_id=gone.id, user_id=fan.id, kind=kind))
    db.session.add(Report(reporter=fans[0], user=poster, reason=ReportReason.SCAM))
    db.session.commit()
    login_as(client, admin)
    page = client.get("/admin").get_data(as_text=True)
    assert "Reactions on their updates: 1 kudos · 0 👍 · 2 🤨" in page
