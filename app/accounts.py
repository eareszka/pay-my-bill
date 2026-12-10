from sqlalchemy import delete, or_, update

from app.extensions import db
from app.models import (
    DELETED_EMAIL_DOMAIN,
    DELETED_POST_BODY,
    DELETED_POST_TITLE,
    Block,
    Donation,
    LoginAttempt,
    Post,
    PostStatus,
    PushDevice,
    Reaction,
    User,
)


def delete_post(post: Post) -> list[str]:
    """Delete or scrub a post. Returns its photo keys, to discard once the change commits."""
    photo_keys = post.take_photos()
    # Any recorded gift keeps the post as a scrubbed shell, so donors keep their
    # credit and their "I sent it" record (T14). Only gift-free posts are removed.
    if not post.donations:
        db.session.delete(post)
        return photo_keys
    post.title = DELETED_POST_TITLE
    post.body = DELETED_POST_BODY
    post.update_body = None  # update_posted_at stays: the update was still made
    if post.status == PostStatus.OPEN:
        post.close()
    return photo_keys


def anonymize(user: User) -> list[str]:
    """Scrub an account. Returns photo keys to discard once the change commits."""
    photo_keys = [key for post in list(user.posts) for key in delete_post(post)]
    # Every throttle row that names the account, so its email doesn't outlive it (#169).
    identifiers = (
        user.username,
        user.email,
        f"reset:{user.email}",
        f"reset-sent:{user.id}",
        f"verify:{user.id}",
    )
    db.session.execute(delete(LoginAttempt).where(LoginAttempt.identifier.in_(identifiers)))
    db.session.execute(delete(Reaction).where(Reaction.user_id == user.id))
    db.session.execute(delete(PushDevice).where(PushDevice.user_id == user.id))
    db.session.execute(
        delete(Block).where(or_(Block.blocker_id == user.id, Block.blocked_id == user.id))
    )
    db.session.execute(update(Donation).where(Donation.donor_id == user.id).values(payer_name=None))
    user.username = f"deleted-{user.id}"
    user.email = f"deleted-{user.id}{DELETED_EMAIL_DOMAIN}"
    user.password_hash = "!"  # noqa: S105 - not a hash, so no password matches
    user.email_verified_at = None
    user.city = user.state = user.bio = None
    user.cashapp_handle = user.venmo_handle = user.paypal_handle = None
    user.show_less = None
    # Admin notices would keep going to the placeholder address (#360).
    user.is_admin = False
    return photo_keys
