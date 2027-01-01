import click
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import joinedload
from werkzeug.wrappers import Response

from app import numbers as usage
from app import photos
from app.accounts import anonymize
from app.auth import admin_required
from app.extensions import db
from app.farm_flags import CLUSTER_SIZE, suspected_farms
from app.forms import EmptyForm
from app.mail import send_later
from app.models import (
    DELETED_EMAIL_DOMAIN,
    MAX_DB_INT,
    AdminAction,
    PhotoDelete,
    Post,
    PostStatus,
    Reaction,
    ReactionKind,
    Report,
    ReportReason,
    User,
    utcnow,
)
from app.urls import site_url

bp = Blueprint("admin", __name__, url_prefix="/admin")


def notify_admins(subject: str, body: str) -> None:
    # Not banned or deleted ones: accounts deleted before #360 kept the flag, and their
    # placeholder addresses go nowhere.
    admins = db.session.scalars(
        select(User).where(
            User.is_admin.is_(True),
            User.banned_at.is_(None),
            ~User.email.endswith(DELETED_EMAIL_DOMAIN),
        )
    ).all()
    link = site_url("admin.queue")
    for admin in admins:
        send_later(admin.email, subject, f"{body}\n\nReview it: {link}")


def _resolve(*where: object, resolution: str) -> None:
    db.session.execute(
        update(Report)
        .where(Report.resolved_at.is_(None), *where)  # type: ignore[arg-type]
        .values(resolved_at=utcnow(), resolution=resolution)
    )


def _post(post_id: int) -> Post:
    post = db.session.get(Post, post_id) if post_id <= MAX_DB_INT else None
    if post is None:
        abort(404)
    return post


def _log(action: str, target: str) -> None:
    """Record an admin action; it commits with the change it describes."""
    admin_id = current_user.id if current_user and current_user.is_authenticated else None
    db.session.add(AdminAction(admin_id=admin_id, action=action, target=target[:200]))


def _about(post: Post) -> str:
    return f"post {post.id} by {post.user.username}: {post.title}"


RECENT_ACTIONS = 25


def reaction_counts(user_ids: set[int | None]) -> dict[int, dict[ReactionKind, int]]:
    """Reactions on each person's updates, deleted posts included, so 🤨 isn't lost (#73)."""
    rows = db.session.execute(
        select(Post.user_id, Reaction.kind, func.count())
        .join(Post, Reaction.post_id == Post.id)
        .where(Post.user_id.in_(user_ids))
        .group_by(Post.user_id, Reaction.kind)
    )
    counts: dict[int, dict[ReactionKind, int]] = {}
    for user_id, kind, count in rows:
        counts.setdefault(user_id, {})[kind] = count
    return counts


@bp.get("")
@admin_required
def queue() -> str:
    flagged = db.session.scalars(
        select(Post)
        .options(joinedload(Post.user))
        .where(Post.status == PostStatus.PENDING_REVIEW)
        .order_by(Post.created_at)
    ).all()
    reports = db.session.scalars(
        select(Report)
        .options(joinedload(Report.reporter), joinedload(Report.post), joinedload(Report.user))
        .where(Report.resolved_at.is_(None))
        .order_by(Report.created_at)
    ).all()
    actions = db.session.scalars(
        select(AdminAction)
        .options(joinedload(AdminAction.admin))
        .order_by(AdminAction.created_at.desc(), AdminAction.id.desc())
        .limit(RECENT_ACTIONS)
    ).all()
    people = {post.user_id for post in flagged} | {
        report.post.user_id if report.post else report.user_id for report in reports
    }
    return render_template(
        "admin/queue.html",
        reactions=reaction_counts(people),
        flagged=flagged,
        reports=reports,
        farms=suspected_farms(),
        cluster_size=CLUSTER_SIZE,
        actions=actions,
        form=EmptyForm(),
    )


@bp.get("/numbers")
@admin_required
def numbers() -> str:
    return render_template("admin/numbers.html", total=usage.count(), weeks=usage.weekly())


@bp.post("/posts/<int:post_id>/approve")
@admin_required
def approve(post_id: int) -> Response:
    post = _post(post_id)
    if post.status == PostStatus.PENDING_REVIEW:
        post.status = PostStatus.OPEN
        # Its 30 days start now, so time in review doesn't use up the window (#68).
        post.created_at = utcnow()
        _resolve(Report.post_id == post.id, resolution="approved")
        _log("approve", _about(post))
        db.session.commit()
        flash(f"Approved “{post.title}”.", "success")
    return redirect(url_for("admin.queue"))


@bp.post("/posts/<int:post_id>/remove")
@admin_required
def remove(post_id: int) -> Response:
    post = _post(post_id)
    post.status = PostStatus.REMOVED
    # A removed post's photos go too, or their URLs stay public (#144).
    photo_keys = post.take_photos()
    _resolve(Report.post_id == post.id, resolution="removed")
    _log("remove post", _about(post))
    db.session.commit()
    for key in photo_keys:
        photos.discard(key)
    flash(f"Removed “{post.title}”.", "success")
    return redirect(url_for("admin.queue"))


@bp.post("/posts/<int:post_id>/remove-photo")
@admin_required
def remove_photo(post_id: int) -> Response:
    post = _post(post_id)
    return _remove_photos(post, post.take_post_photos(), "remove photo", "the photos")


@bp.post("/posts/<int:post_id>/remove-update-photo")
@admin_required
def remove_update_photo(post_id: int) -> Response:
    post = _post(post_id)
    return _remove_photos(post, post.take_update_photo(), "remove update photo", "the update photo")


def _remove_photos(post: Post, photo_keys: list[str], action: str, what: str) -> Response:
    _resolve(
        Report.post_id == post.id, Report.reason == ReportReason.PHOTO, resolution="photo_removed"
    )
    _log(action, _about(post))
    db.session.commit()
    for key in photo_keys:
        photos.discard(key)
    flash(f"Removed {what} from “{post.title}”.", "success")
    return redirect(url_for("admin.queue"))


def _ban(user: User) -> list[str]:
    """Ban the user. Returns photo keys to discard once the change commits."""
    user.banned_at = utcnow()
    _log("ban", f"user {user.username}")
    photo_keys: list[str] = []
    # Every post goes, closed and funded ones too, so gifts to them stop
    # counting toward anyone's rewards (#147).
    for post in user.posts:
        post.status = PostStatus.REMOVED
        photo_keys += post.take_photos()
    _resolve(
        or_(Report.user_id == user.id, Report.post_id.in_([p.id for p in user.posts])),
        resolution="banned",
    )
    return photo_keys


@bp.post("/users/<int:user_id>/ban")
@admin_required
def ban(user_id: int) -> Response:
    user = db.session.get(User, user_id) if user_id <= MAX_DB_INT else None
    if user is None or user.is_admin:
        abort(404)
    photo_keys = _ban(user)
    db.session.commit()
    for key in photo_keys:
        photos.discard(key)
    flash(f"Banned {user.username}. Their posts and profile are hidden.", "success")
    return redirect(url_for("admin.queue"))


@bp.post("/users/<int:user_id>/ban-cluster")
@admin_required
def ban_cluster(user_id: int) -> Response:
    # Recomputed here, so only accounts the queue still flags are banned.
    flag = next((f for f in suspected_farms() if f.donor.id == user_id), None)
    if flag is None:
        abort(404)
    # Only the accounts the admin saw, never one that joined the cluster since.
    # ASCII only: "²" passes isdigit() but not int() (#362).
    ids = request.args.get("ids", "").split(",")
    seen = {int(id_) for id_ in ids if id_.isascii() and id_.isdigit()}
    cluster = [u for u in flag.cluster if u.id in seen]
    targets = [u for u in (flag.donor, *cluster) if not u.is_admin and not u.is_banned]
    photo_keys = [key for user in targets for key in _ban(user)]
    db.session.commit()
    for key in photo_keys:
        photos.discard(key)
    flash(f"Banned {', '.join(u.username for u in targets)}.", "success")
    return redirect(url_for("admin.queue"))


@bp.post("/reports/<int:report_id>/dismiss")
@admin_required
def dismiss(report_id: int) -> Response:
    report = db.session.get(Report, report_id) if report_id <= MAX_DB_INT else None
    if report is None:
        abort(404)
    _resolve(Report.id == report.id, resolution="dismissed")
    if report.post:
        target = _about(report.post)
    else:
        target = f"user {report.user.username}" if report.user else "a user"
    _log("dismiss report", f"report {report.id} on {target}")
    db.session.commit()
    flash("Report dismissed.", "success")
    return redirect(url_for("admin.queue"))


@bp.cli.command("grant")
@click.argument("email")
def grant_command(email: str) -> None:
    """Make the account with this email an admin."""
    user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise click.ClickException(f"No account uses {email}.")
    if user.is_banned or user.is_deleted:
        raise click.ClickException(
            f"{user.username} is banned or deleted, so it can't be an admin."
        )
    user.is_admin = True
    _log("grant admin", f"user {user.username}")
    db.session.commit()
    click.echo(f"{user.username} is now an admin.")


@bp.cli.command("revoke")
@click.argument("email")
def revoke_command(email: str) -> None:
    """Take admin away from the account with this email."""
    user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise click.ClickException(f"No account uses {email}.")
    if not user.is_admin:
        raise click.ClickException(f"{user.username} isn't an admin.")
    user.is_admin = False
    _log("revoke admin", f"user {user.username}")
    db.session.commit()
    click.echo(f"{user.username} is no longer an admin.")
    _warn_if_no_admins()


def _warn_if_no_admins() -> None:
    if not db.session.scalar(select(User.id).where(User.is_admin.is_(True))):
        click.echo("Warning: no admins are left, so nobody can open /admin.", err=True)


@bp.cli.command("delete-account")
@click.argument("email")
def delete_account_command(email: str) -> None:
    """Delete the account with this email as Settings would, for someone who can't log in."""
    user = db.session.scalar(select(User).where(User.email == email.strip().lower()))
    if user is None:
        raise click.ClickException(f"No account uses {email}.")
    prompt = f"Delete {user.username} for good?"
    if user.is_banned:
        prompt += " It's banned, so this frees its email for a new sign-up."
    click.confirm(prompt, abort=True)
    was_admin = user.is_admin
    photo_keys = anonymize(user)
    # Queued in the same commit, so the photos go even when this runs somewhere without the
    # bucket's keys: the daily job deletes whatever waits in the queue (#149).
    for key in photo_keys:
        db.session.merge(PhotoDelete(key=key))
    # The id, not the name, so the old username goes with the account.
    _log("delete account on request", f"user {user.id}")
    db.session.commit()
    # Only this account's photos: the rest of the queue is the daily job's.
    waiting = len(set(photo_keys))
    if photo_keys and current_app.config["R2_BUCKET"]:
        _, waiting = photos.retry_deletes(photo_keys)
    click.echo(f"Deleted. The account is now {user.username}.")
    if waiting:
        click.echo(f"Photos still in storage: {waiting}. The daily job deletes them.")
    # Deleting takes admin away (#360), so this can leave nobody to open /admin, as revoke can.
    if was_admin:
        _warn_if_no_admins()
