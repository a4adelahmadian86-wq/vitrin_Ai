from dataclasses import replace

import pytest

from vitrin_ai.channel_analytics import summarize_public_channel
from vitrin_ai.eitaa_public import PublicChannelPost


def post(post_id, views, photos=()):
    return PublicChannelPost(
        post_id=post_id,
        url=f"https://eitaa.com/sample_channel/{post_id}",
        text=f"پست {post_id}",
        published_at="2026-11-25T08:00:00+03:30",
        views=views,
        photos=photos,
    )


def test_analytics_excludes_unknown_views_from_average_and_ranking():
    result = summarize_public_channel([
        post(1, 100),
        post(2, None),
        post(3, 300, ("https://eitaa.com/photo.jpg",)),
        post(4, 200),
    ])
    assert result.total_posts == 4
    assert result.known_views == 3
    assert result.unknown_views == 1
    assert result.total_known_views == 600
    assert result.average_views == 200
    assert result.median_views == 200
    assert result.photo_posts == 1
    assert [item.post_id for item in result.top_posts] == [3, 4, 1]


def test_analytics_returns_none_when_no_view_counts_are_available():
    result = summarize_public_channel([post(1, None), post(2, None)])
    assert result.total_known_views == 0
    assert result.average_views is None
    assert result.median_views is None
    assert result.top_posts == ()


def test_analytics_handles_empty_snapshots():
    result = summarize_public_channel([])
    assert result.total_posts == 0
    assert result.known_views == 0
    assert result.unknown_views == 0
    assert result.photo_posts == 0
    assert result.average_views is None


def test_analytics_rejects_invalid_view_counts():
    with pytest.raises(ValueError, match="non-negative integers"):
        summarize_public_channel([post(1, -1)])
    with pytest.raises(ValueError, match="non-negative integers"):
        summarize_public_channel([replace(post(1, 1), views=True)])
