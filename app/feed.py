"""The feed's pages (ADR 0021).

The earned top card comes first (ADR 0013); every other open post follows, newest first,
with the categories the viewer sees less of moved later (ADR 0018). Pages are cut by a
cursor rather than a position, so a post added mid-scroll never makes another one repeat
or vanish (#87).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, Select, and_, case, not_, or_, select
from sqlalchemy.orm import joinedload

from app.blocks import visible_posts
from app.extensions import db
from app.models import Post, PostCategory, PostKind, as_utc, open_posts
from app.top_spot import top_post

PAGE_SIZE = 10
# A reload re-renders every card it had loaded, up to this many.
MAX_THROUGH = 200
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
MICROSECOND = timedelta(microseconds=1)


@dataclass(frozen=True)
class Cursor:
    """Where a card sits in the order: its category, then newest first.

    It carries the category, not whether that category is shown less, so the server places it
    against whatever the viewer sees less of now: Show less or Undo mid-scroll never leaves a
    page pointing at the wrong part of the feed.
    """

    category: PostCategory
    created_at: datetime
    post_id: int

    @classmethod
    def of(cls, post: Post) -> "Cursor":
        return cls(post.category, as_utc(post.created_at), post.id)

    def dump(self) -> str:
        return f"{self.category.value}-{(self.created_at - EPOCH) // MICROSECOND}-{self.post_id}"

    @classmethod
    def parse(cls, raw: str | None) -> "Cursor | None":
        """Read a cursor from a link; anything malformed reads as none."""
        try:
            category, micros, post_id = (raw or "").split("-")
            created_at = EPOCH + timedelta(microseconds=int(micros))
            cursor = cls(PostCategory(category), created_at, int(post_id))
        except (ValueError, OverflowError):
            return None
        return cursor if cursor.post_id > 0 else None


@dataclass(frozen=True)
class FeedPage:
    posts: list[Post]
    top_id: int | None  # the earned top card, so later pages can leave it out
    next: Cursor | None  # where the next page starts; none at the end


def _later(less: set[PostCategory]) -> ColumnElement[int] | None:
    return case((Post.category.in_(less), 1), else_=0) if less else None


def _after(cursor: Cursor, less: set[PostCategory]) -> ColumnElement[bool]:
    """Posts that come after the cursor in the feed's order."""
    newer_first = or_(
        Post.created_at < cursor.created_at,
        and_(Post.created_at == cursor.created_at, Post.id < cursor.post_id),
    )
    later = _later(less)
    if later is None:
        # With nothing shown less, every post sits in one part.
        return newer_first
    part = int(cursor.category in less)
    return or_(later > part, and_(later == part, newer_first))


def _ordered(kind: PostKind | None, less: set[PostCategory], top_id: int | None) -> Select[Post]:
    later = _later(less)
    query = (
        select(Post)
        .options(joinedload(Post.user))
        .where(open_posts(), visible_posts())
        .order_by(*([later] if later is not None else []), Post.created_at.desc(), Post.id.desc())
    )
    if kind:
        query = query.where(Post.kind == kind)
    if top_id:
        query = query.where(Post.id != top_id)
    return query


def _page(query: Select[Post], size: int, top: Post | None = None) -> FeedPage:
    rows = list(db.session.scalars(query.limit(size + 1)).unique())
    shown = rows[:size]
    more = len(rows) > size
    return FeedPage(
        posts=([top] if top else []) + shown,
        top_id=top.id if top else None,
        next=Cursor.of(shown[-1]) if more and shown else None,
    )


def first_page(kind: PostKind | None, less: set[PostCategory], size: int = PAGE_SIZE) -> FeedPage:
    top = top_post(kind)
    top_id = top.id if top else None
    return _page(_ordered(kind, less, top_id), size - (1 if top else 0), top)


def page_after(
    kind: PostKind | None, less: set[PostCategory], after: Cursor, top_id: int | None
) -> FeedPage:
    query = _ordered(kind, less, top_id).where(_after(after, less))
    page = _page(query, PAGE_SIZE)
    return FeedPage(posts=page.posts, top_id=top_id, next=page.next)


def page_through(kind: PostKind | None, less: set[PostCategory], through: Cursor) -> FeedPage:
    """Everything up to and including the cursor, as a reload of a scrolled feed shows it."""
    top = top_post(kind)
    top_id = top.id if top else None
    query = _ordered(kind, less, top_id).where(not_(_after(through, less)))
    page = _page(query, MAX_THROUGH, top)
    if page.next is not None:
        return page
    # The reload stops at the cursor, so the next page starts after its last card, or after the
    # cursor itself when every card up to it has closed since, if anything waits.
    rest = page.posts[1:] if top else page.posts
    last = Cursor.of(rest[-1]) if rest else through
    waiting = _ordered(kind, less, top_id).where(_after(last, less)).limit(1)
    if db.session.scalars(waiting).first() is None:
        return page
    return FeedPage(posts=page.posts, top_id=top_id, next=last)
