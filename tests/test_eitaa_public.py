import pytest

from vitrin_ai.eitaa_public import (
    PublicChannelError,
    PublicEitaaChannelReader,
    _ChannelHTMLParser,
    _SameOriginRedirect,
)


def test_public_channel_parser_extracts_only_public_post_metadata():
    source = """
    <div class="etme_widget_message_wrap">
      <div class="etme_widget_message" data-post="sample_channel/123">
        <a class="etme_widget_message_owner_name">مالک کانال</a>
        <div class="etme_widget_message_text">سلام <b>دوستان</b><br>پست آموزشی</div>
        <span class="etme_widget_message_views" data-count="1250">۱.۲ هزار</span>
        <time class="time" datetime="2026-11-24T12:30:00+03:30"></time>
        <a class="etme_widget_message_photo_wrap" style="background-image:url('/file/photo.jpg')"></a>
      </div>
      <div class="etme_widget_message" data-post="sample_channel/124">
        <div class="etme_widget_message_text">پست دوم</div>
        <span class="etme_widget_message_views">۴۵۶ بازدید</span>
      </div>
    </div>
    """
    parser = _ChannelHTMLParser("sample_channel")
    parser.feed(source)
    posts = sorted(parser.posts, key=lambda item: item.post_id)
    assert [item.post_id for item in posts] == [123, 124]
    assert posts[0].text == "سلام دوستان\nپست آموزشی"
    assert posts[0].views == 1250
    assert posts[0].published_at == "2026-11-24T12:30:00+03:30"
    assert posts[0].photos == ("https://eitaa.com/file/photo.jpg",)
    assert posts[0].url == "https://eitaa.com/sample_channel/123"
    assert posts[1].views == 456
    assert _ChannelHTMLParser._parse_views("۱.۲ هزار") == 1200
    assert _ChannelHTMLParser._parse_views("1,200 views") == 1200


def test_public_channel_username_is_strictly_validated():
    reader = PublicEitaaChannelReader()
    assert reader.validate_username("@sample_channel") == "sample_channel"
    for invalid in ("https://evil.example/channel", "a/b", "two words", "", "x"):
        with pytest.raises(PublicChannelError):
            reader.validate_username(invalid)


def test_public_channel_parser_rejects_empty_or_unrecognized_page():
    parser = _ChannelHTMLParser("sample_channel")
    parser.feed("<html><body><div>not a channel page</div></body></html>")
    assert parser.posts == []



def test_public_reader_blocks_cross_origin_redirects():
    redirect = _SameOriginRedirect()
    with pytest.raises(PublicChannelError, match="مبدأ غیرمجاز"):
        redirect.redirect_request(
            None, None, 302, "Found", {}, "https://evil.example/steal"
        )
