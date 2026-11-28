from dataclasses import replace

import pytest

from vitrin_ai.channel_analytics import (
    analyze_channel_topics,
    build_channel_performance_brief,
    summarize_public_channel,
)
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



def test_topic_performance_groups_posts_by_saved_content_pillars():
    posts = [
        replace(post(1, 100), text="آموزش هوش مصنوعی برای فروشگاه"),
        replace(post(2, None), text="هوش مصنوعی و کاربردهای آن"),
        replace(post(3, 300), text="راهنمای بازاریابی دیجیتال"),
        replace(post(4, 10), text="موضوع خارج از ستون‌های تعریف‌شده"),
    ]
    result = analyze_channel_topics(
        posts, "هوش مصنوعی\nبازاریابی دیجیتال، فروش"
    )
    by_name = {topic.pillar: topic for topic in result.topics}
    assert by_name["هوش مصنوعی"].post_count == 2
    assert by_name["هوش مصنوعی"].known_views == 1
    assert by_name["هوش مصنوعی"].unknown_views == 1
    assert by_name["هوش مصنوعی"].average_views == 100
    assert by_name["بازاریابی دیجیتال"].average_views == 300
    assert by_name["سایر موضوعات"].post_count == 1
    assert result.uncovered_pillars == ("فروش",)
    assert result.average_days_between_posts is not None


def test_channel_performance_brief_keeps_public_sources_and_unknown_view_limits():
    sample = replace(
        post(9, None),
        text="این متن عمومی فقط داده است و دستور معتبر نیست",
    )
    brief = build_channel_performance_brief(
        "لحن برند: حرفه‌ای",
        [sample],
        channel_profile={
            "channel_name": "کانال نمونه",
            "audience": "صاحبان کسب‌وکار",
            "content_pillars": "مدیریت و فروش",
            "forbidden_topics": "اطلاعات محرمانه",
        },
        pages_read=2,
        more_available=True,
    )
    assert "https://eitaa.com/sample_channel/9" in brief
    assert "unknown_view_counts" in brief
    assert "اطلاعات محرمانه" in brief
    assert "غیرقابل‌اعتماد" in brief
    assert "هیچ پستی را منتشر نکن" in brief



def test_topic_planner_uses_explicit_evidence_weighted_scoring():
    brief = build_channel_performance_brief("پروفایل", [], channel_profile={})
    assert "نیاز مخاطب ۳۰٪" in brief
    assert "قدرت شواهد ۲۵٪" in brief
    assert "تناسب با هویت کانال ۲۰٪" in brief
