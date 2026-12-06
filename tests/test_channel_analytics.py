from dataclasses import replace
import json

import pytest

from vitrin_ai.channel_analytics import (
    analyze_channel_topics,
    build_channel_performance_brief,
    extract_selected_topic_draft,
    summarize_public_channel,
)
from vitrin_ai.eitaa_public import PublicChannelPost


def _visual_brief(
    *,
    media_type="تصویر ثابت",
    ratio="4:5",
    dimensions="1080×1350 px",
    overlay="ندارد",
    scenes="یک قاب ثابت",
    audio="",
):
    value = (
        f"نوع رسانه: {media_type}\n"
        "هدف ارتباطی: معرفی کاربردهای عملی هوش مصنوعی\n"
        "سوژه اصلی: میز کار ساده با یک لپ‌تاپ\n"
        "ترکیب‌بندی: قاب عمودی با سوژه در مرکز و فضای خلوت در بالا\n"
        f"نسبت تصویر: {ratio}\n"
        f"ابعاد پیشنهادی فایل: {dimensions}\n"
        "پرامپت آماده کپی: یک تصویر مینیمال با نور نرم و پس‌زمینه روشن بساز؛ بدون نوشته داخل تصویر.\n"
        "پالت رنگ: آبی و خاکستری خنثی با کنتراست مناسب\n"
        f"متن دقیق روی رسانه: {overlay}\n"
        "فضای امن متن فارسی: نیاز نیست\n"
        "متن جایگزین: میز کار ساده با لپ‌تاپ در فضای روشن\n"
        f"نماها/فریم‌ها: {scenes}\n"
        "محدودیت‌ها: بدون لوگوی ساختگی، آمار یا سبک دارای حق نشر."
    )
    if audio:
        value += f"\nموسیقی/صدا: {audio}"
    return value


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
    assert "این فعلاً توسط کارفرما نبوده و خودمون فرضی ساختیم" in brief
    assert '"visual_brief": "..."' in brief
    assert "[[VITRIN_SELECTED_TOPIC_DRAFT]]" in brief
    assert "URLهای موجود در منابع تحقیق" in brief



def test_extract_selected_topic_draft_validates_and_returns_only_post_content():
    text = """گزارش تحلیل
[[VITRIN_SELECTED_TOPIC_DRAFT]]
{
  "selected_topic": "آموزش کاربردی هوش مصنوعی",
  "title": "۵ کاربرد هوش مصنوعی",
  "body": "متن کامل پست با CTA و هشتگ",
  "cta": "نظر خود را بنویسید",
  "hashtags": ["هوش_مصنوعی"],
  "source_urls": ["https://example.com/source"],
  "visual_brief": "نوع رسانه: تصویر ثابت\\nهدف ارتباطی: معرفی کاربردهای عملی هوش مصنوعی\\nسوژه اصلی: میز کار ساده با یک لپ‌تاپ و نمودارهای انتزاعی\\nترکیب‌بندی: قاب عمودی با سوژه در مرکز و فضای خلوت در بالا\\nنسبت تصویر: 4:5\\nابعاد پیشنهادی فایل: 1080×1350 px\\nپرامپت آماده کپی: یک تصویر آموزشی مینیمال با نور نرم و پس‌زمینه روشن بساز؛ بدون نوشته داخل تصویر.\\nپالت رنگ: آبی و خاکستری خنثی با کنتراست مناسب\\nمتن دقیق روی رسانه: ندارد\\nفضای امن متن فارسی: نیاز نیست\\nمتن جایگزین: میز کار ساده با لپ‌تاپ و نمودارهای انتزاعی در فضای روشن\\nنماها/فریم‌ها: یک قاب ثابت\\nمحدودیت‌ها: بدون لوگوی ساختگی، ادعای عددی یا سبک دارای حق نشر."
}
[[/VITRIN_SELECTED_TOPIC_DRAFT]]
"""
    result = extract_selected_topic_draft(text)
    assert result["selected_topic"] == "آموزش کاربردی هوش مصنوعی"
    assert result["title"] == "۵ کاربرد هوش مصنوعی"
    assert result["body"] == "۵ کاربرد هوش مصنوعی\n\nمتن کامل پست با CTA و هشتگ"
    assert result["source_urls"] == ["https://example.com/source"]
    assert result["visual_brief"].startswith("نوع رسانه: تصویر ثابت")


def test_extract_selected_topic_draft_rejects_invalid_or_unsafe_payloads():
    with pytest.raises(ValueError, match="پیدا نشد"):
        extract_selected_topic_draft("گزارش بدون بلوک پیش‌نویس")
    with pytest.raises(ValueError, match="JSON معتبر نیست"):
        extract_selected_topic_draft(
            "[[VITRIN_SELECTED_TOPIC_DRAFT]]{bad json}[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
        )
    unsafe = """[[VITRIN_SELECTED_TOPIC_DRAFT]]
    {"selected_topic":"موضوع","title":"عنوان","body":"متن","source_urls":["javascript:alert(1)"]}
    [[/VITRIN_SELECTED_TOPIC_DRAFT]]"""
    with pytest.raises(ValueError, match="HTTPS"):
        extract_selected_topic_draft(unsafe)





def test_extract_selected_topic_draft_rejects_multiline_title():
    payload = """[[VITRIN_SELECTED_TOPIC_DRAFT]]
    {
      "selected_topic": "موضوع",
      "title": "عنوان\\nدوم",
      "body": "عنوان\\nدوم\\nمتن"
    }
    [[/VITRIN_SELECTED_TOPIC_DRAFT]]"""
    with pytest.raises(ValueError, match="عنوان پست باید تک‌خطی"):
        extract_selected_topic_draft(payload)



def test_extract_selected_topic_draft_requires_title_on_its_own_first_line():
    payload = """[[VITRIN_SELECTED_TOPIC_DRAFT]]
    {
      "selected_topic": "موضوع",
      "title": "عنوان",
      "body": "عنوان فرعی و ادامه متن"
    }
    [[/VITRIN_SELECTED_TOPIC_DRAFT]]"""
    result = extract_selected_topic_draft(payload)
    assert result["body"] == "عنوان\n\nعنوان فرعی و ادامه متن"



def test_channel_performance_brief_samples_both_top_viewed_and_recent_posts():
    from datetime import datetime, timedelta, timezone
    import json

    now = datetime(2026, 11, 30, tzinfo=timezone.utc)
    posts = [
        PublicChannelPost(
            post_id=index,
            url=f"https://eitaa.com/sample_channel/{index}",
            text=f"پست {index}",
            published_at=(now - timedelta(days=30 - index)).isoformat(),
            views=(100_000 if index == 1 else index * 10),
            photos=(),
        )
        for index in range(1, 16)
    ]
    brief = build_channel_performance_brief("پروفایل", posts, channel_profile={})
    marker = "گزارش ساختاریافته آمار و نمونه پست‌ها (JSON):\n"
    payload_text = brief.split(marker, 1)[1].split("\n\nمنابع پست‌های عمومی مشاهده‌شده", 1)[0]
    payload = json.loads(payload_text)
    samples = payload["sample_posts"]
    ids = {item["post_id"] for item in samples}
    assert 1 in ids  # Highest-viewed post.
    assert 15 in ids  # Most recent post, despite lower views.
    assert any(item["selection_reason"] == "top_views" for item in samples)
    assert any(item["selection_reason"] == "recent" for item in samples)




def test_channel_performance_brief_does_not_infer_recency_without_timestamps():
    import json

    posts = [post(index, index * 10) for index in range(1, 8)]
    brief = build_channel_performance_brief("پروفایل", posts, channel_profile={})
    marker = "گزارش ساختاریافته آمار و نمونه پست‌ها (JSON):\n"
    payload_text = brief.split(marker, 1)[1].split("\n\nمنابع پست‌های عمومی مشاهده‌شده", 1)[0]
    payload = json.loads(payload_text)
    assert all(item["selection_reason"] != "recent" for item in payload["sample_posts"])



def test_topic_planner_uses_explicit_evidence_weighted_scoring():
    brief = build_channel_performance_brief("پروفایل", [], channel_profile={})
    assert "نیاز مخاطب ۳۰٪" in brief
    assert "قدرت شواهد ۲۵٪" in brief
    assert "تناسب با هویت کانال ۲۰٪" in brief


def test_extract_selected_topic_draft_rejects_multiple_structured_blocks():
    payload = json.dumps({
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\\n\\nمتن کامل",
        "cta": "",
        "hashtags": [],
        "source_urls": [],
    }, ensure_ascii=False)
    response = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\\n" + payload
        + "\\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]\\n"
        + "تحلیل تکمیلی\\n"
        + "[[VITRIN_SELECTED_TOPIC_DRAFT]]\\n" + payload
        + "\\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    with pytest.raises(ValueError, match="دقیقاً یک بلوک"):
        extract_selected_topic_draft(response)


def test_extract_selected_topic_draft_rejects_unpaired_or_reversed_markers():
    payload = json.dumps({
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\\n\\nمتن کامل",
        "cta": "",
        "hashtags": [],
        "source_urls": [],
    }, ensure_ascii=False)
    with pytest.raises(ValueError, match="دقیقاً یک بلوک"):
        extract_selected_topic_draft(
            "[[VITRIN_SELECTED_TOPIC_DRAFT]]" + payload
            + "[[VITRIN_SELECTED_TOPIC_DRAFT]]"
            + "[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
        )
    with pytest.raises(ValueError, match="پیدا نشد"):
        extract_selected_topic_draft(
            "[[/VITRIN_SELECTED_TOPIC_DRAFT]]" + payload
            + "[[VITRIN_SELECTED_TOPIC_DRAFT]]"
        )


def test_extract_selected_topic_draft_rejects_invalid_visual_brief():
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\n\nمتن",
        "visual_brief": 123,
    }
    text = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]"
        + json.dumps(payload, ensure_ascii=False)
        + "[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    with pytest.raises(ValueError, match="visual_brief باید متن"):
        extract_selected_topic_draft(text)

    payload["visual_brief"] = "x" * 2501
    text = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]"
        + json.dumps(payload, ensure_ascii=False)
        + "[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    with pytest.raises(ValueError, match="۲۵۰۰ نویسه"):
        extract_selected_topic_draft(text)


def test_extract_selected_topic_draft_defaults_missing_visual_brief_to_empty():
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\n\nمتن",
        "source_urls": [],
    }
    text = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]"
        + json.dumps(payload, ensure_ascii=False)
        + "[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    assert extract_selected_topic_draft(text)["visual_brief"] == ""



def test_extract_selected_topic_draft_rejects_overlay_text_not_in_approved_copy():
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\n\nمتن عمومی پست",
        "cta": "نظر خود را بنویسید",
        "hashtags": [],
        "source_urls": [],
        "visual_brief": _visual_brief(overlay="تخفیف قطعی ۵۰ درصدی"),
    }
    wrapped = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    with pytest.raises(ValueError, match="متن روی رسانه باید عیناً"):
        extract_selected_topic_draft(wrapped)


def test_extract_selected_topic_draft_rejects_dimensions_that_do_not_match_ratio():
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\n\nمتن عمومی پست",
        "visual_brief": _visual_brief(ratio="4:5", dimensions="1080×1080 px"),
    }
    wrapped = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    with pytest.raises(ValueError, match="ابعاد پیشنهادی فایل"):
        extract_selected_topic_draft(wrapped)


def test_extract_selected_topic_draft_requires_timed_scenes_for_video():
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\n\nمتن عمومی پست",
        "visual_brief": _visual_brief(
            media_type="ویدئوی کوتاه",
            ratio="9:16",
            dimensions="1080×1920 px",
            scenes="",
            audio="صدای گفتار بدون موسیقی دارای حق نشر",
        ),
    }
    wrapped = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    with pytest.raises(ValueError, match="۲ تا ۵ نمای زمان‌بندی‌شده"):
        extract_selected_topic_draft(wrapped)


def test_extract_selected_topic_draft_accepts_bounded_video_storyboard():
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\n\nمتن عمومی پست",
        "visual_brief": _visual_brief(
            media_type="ویدئوی کوتاه",
            ratio="9:16",
            dimensions="1080×1920 px",
            scenes=(
                "\n1) 0-2 ثانیه: نمایش مسئله در یک قاب ساده"
                "\n2) 2-5 ثانیه: نمایش راه‌حل با حرکت آرام دوربین"
                "\n3) 5-8 ثانیه: پایان با فضای خالی برای متن"
            ),
            audio="صدای گفتار کوتاه و بدون موسیقی دارای حق نشر",
        ),
    }
    wrapped = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    result = extract_selected_topic_draft(wrapped)
    assert "ویدئوی کوتاه" in result["visual_brief"]
    assert "3) 5-8 ثانیه" in result["visual_brief"]



def _extract_with_visual_brief(brief):
    payload = {
        "selected_topic": "موضوع",
        "title": "عنوان",
        "body": "عنوان\\n\\nمتن عمومی پست",
        "visual_brief": brief,
    }
    wrapped = (
        "[[VITRIN_SELECTED_TOPIC_DRAFT]]\\n"
        + json.dumps(payload, ensure_ascii=False)
        + "\\n[[/VITRIN_SELECTED_TOPIC_DRAFT]]"
    )
    return extract_selected_topic_draft(wrapped)


def test_visual_brief_rejects_dimensions_above_embedded_preview_budget():
    with pytest.raises(ValueError, match="ابعاد پیشنهادی فایل"):
        _extract_with_visual_brief(_visual_brief(ratio="1:1", dimensions="3600×3600 px"))


def test_visual_brief_requires_exactly_one_static_image_frame():
    with pytest.raises(ValueError, match="دقیقاً"):
        _extract_with_visual_brief(_visual_brief(scenes="یک قاب ثابت و یک نمای اضافه"))


def test_visual_brief_rejects_non_sequential_video_scene_numbers():
    brief = _visual_brief(
        media_type="ویدئوی کوتاه",
        ratio="9:16",
        dimensions="1080×1920 px",
        scenes=(
            "\\n1) 0-2 ثانیه: نمایش مسئله"
            "\\n3) 2-5 ثانیه: نمایش راه‌حل"
            "\\n4) 5-8 ثانیه: پایان"
        ),
        audio="صدای گفتار بدون موسیقی دارای حق نشر",
    )
    with pytest.raises(ValueError, match="شماره‌گذاری"):
        _extract_with_visual_brief(brief)


def test_visual_brief_rejects_malformed_numbered_video_scene_lines():
    brief = _visual_brief(
        media_type="ویدئوی کوتاه",
        ratio="9:16",
        dimensions="1080×1920 px",
        scenes=(
            "\\n1) 0-2 ثانیه: نمایش مسئله"
            "\\n2) 2-5 ثانیه: نمایش راه‌حل"
            "\\n3) 5-8: پایان بدون قالب زمان معتبر"
        ),
        audio="صدای گفتار بدون موسیقی دارای حق نشر",
    )
    with pytest.raises(ValueError, match="زمان‌بندی‌شده معتبر"):
        _extract_with_visual_brief(brief)


def test_visual_brief_bounds_video_audio_description_length():
    brief = _visual_brief(
        media_type="ویدئوی کوتاه",
        ratio="9:16",
        dimensions="1080×1920 px",
        scenes=(
            "\\n1) 0-2 ثانیه: نمایش مسئله"
            "\\n2) 2-5 ثانیه: نمایش راه‌حل"
        ),
        audio="ص" * 301,
    )
    with pytest.raises(ValueError, match="موسیقی/صدا"):
        _extract_with_visual_brief(brief)
