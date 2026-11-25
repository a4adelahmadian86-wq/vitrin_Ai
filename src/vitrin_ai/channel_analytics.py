from __future__ import annotations

from dataclasses import dataclass
from statistics import median
from typing import Iterable

from .eitaa_public import PublicChannelPost


@dataclass(frozen=True)
class PublicChannelAnalytics:
    """Descriptive statistics for the posts visible in one public-page snapshot."""

    total_posts: int
    known_views: int
    unknown_views: int
    total_known_views: int
    average_views: float | None
    median_views: float | None
    photo_posts: int
    top_posts: tuple[PublicChannelPost, ...]


def summarize_public_channel(
    posts: Iterable[PublicChannelPost],
) -> PublicChannelAnalytics:
    """Summarize only observed values; unknown view counts are never treated as zero."""
    items = tuple(posts)
    known = [post for post in items if post.views is not None]
    counts = [post.views for post in known]
    # The parser currently emits non-negative integers. Defensively reject malformed
    # values rather than allowing invalid analytics to leak into the UI.
    if any(type(value) is not int or value < 0 for value in counts):
        raise ValueError("View counts must be non-negative integers or None.")
    total = sum(counts)
    return PublicChannelAnalytics(
        total_posts=len(items),
        known_views=len(known),
        unknown_views=len(items) - len(known),
        total_known_views=total,
        average_views=(total / len(counts)) if counts else None,
        median_views=float(median(counts)) if counts else None,
        photo_posts=sum(bool(post.photos) for post in items),
        top_posts=tuple(sorted(
            known, key=lambda post: (post.views, post.post_id), reverse=True
        )),
    )
