"""The feed's pages (ADR 0021).

The earned top card comes first (ADR 0013); every other open post follows, newest first,
with the categories the viewer sees less of moved later (ADR 0018). Pages are cut by a
cursor rather than a position, so a post added mid-scroll never makes another one repeat
or vanish (#87).
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import ColumnElement, Select, and_, case, false, not_, or_, select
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
    """Where a card sits in the order: shown later or not, then newest first."""

    later: int
    created_at: datetime
    post_id: int

    @classmethod
    def of(cls, post: Post, less: set[PostCategory]) -> "Cursor":
        return cls(int(post.category in less), as_utc(post.created_at), post.id)

    def dump(self) -> str:
        return f"{self.later}-{(self.created_at - EPOCH) // MICROSECOND}-{self.post_id}"

    @classmethod
    def parse(cls, raw: str | None) -> "Cursor | None":
        """Read a cursor from a link; anything malformed reads as none."""
        try:
            later, micros, post_id = (int(part) for part in (raw or "").split("-"))
            created_at = EPOCH + timedelta(microseconds=micros)
        except (ValueError, OverflowError):
            return None
        if later not in (0, 1) or post_id < 1:
            return None
        return cls(later, created_at, post_id)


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
        # With nothing shown less, every post sits in the first part.
        return newer_first if cursor.later == 0 else false()
    return or_(later > cursor.later, and_(later == cursor.later, newer_first))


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


def _page(
    query: Select[Post], size: int, less: set[PostCategory], top: Post | None = None
) -> FeedPage:
    rows = list(db.session.scalars(query.limit(size + 1)).unique())
    shown = rows[:size]
    more = len(rows) > size
    return FeedPage(
        posts=([top] if top else []) + shown,
        top_id=top.id if top else None,
        next=Cursor.of(shown[-1], less) if more and shown else None,
    )


def first_page(kind: PostKind | None, less: set[PostCategory], size: int = PAGE_SIZE) -> FeedPage:
    top = top_post(kind)
    top_id = top.id if top else None
    return _page(_ordered(kind, less, top_id), size - (1 if top else 0), less, top)


def page_after(
    kind: PostKind | None, less: set[PostCategory], after: Cursor, top_id: int | None
) -> FeedPage:
    query = _ordered(kind, less, top_id).where(_after(after, less))
    page = _page(query, PAGE_SIZE, less)
    return FeedPage(posts=page.posts, top_id=top_id, next=page.next)


def page_through(kind: PostKind | None, less: set[PostCategory], through: Cursor) -> FeedPage:
    """Everything up to and including the cursor, as a reload of a scrolled feed shows it."""
    top = top_post(kind)
    top_id = top.id if top else None
    query = _ordered(kind, less, top_id).where(not_(_after(through, less)))
    page = _page(query, MAX_THROUGH, less, top)
    rest = page.posts[1:] if top else page.posts
    if page.next is not None or not rest:
        return page
    # The reload stops at the cursor, so the next page starts after its last card, if any waits.
    last = Cursor.of(rest[-1], less)
    waiting = _ordered(kind, less, top_id).where(_after(last, less)).limit(1)
    if db.session.scalars(waiting).first() is None:
        return page
    return FeedPage(posts=page.posts, top_id=top_id, next=last)
