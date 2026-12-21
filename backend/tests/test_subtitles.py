import pytest

from app.services.youtube import SubtitleParseError, parse_plain_text, parse_subtitles

VTT = """WEBVTT
Kind: captions
Language: en

00:00:01.000 --> 00:00:03.500
Welcome to the
<c>course on embeddings.</c>

00:00:03.500 --> 00:00:06.000 align:start position:0%
Embeddings map words to vectors.

00:01:02.250 --> 00:01:04.000
&gt;&gt; Let&#39;s start.
"""

SRT = """1
00:00:01,000 --> 00:00:02,500
Hello there.

2
01:02:03,004 --> 01:02:05,000
Second line
continues here.
"""

ROLLING = """WEBVTT

00:00:00.000 --> 00:00:02.000
we are going to talk about

00:00:02.000 --> 00:00:02.010
we are going to talk about

00:00:02.010 --> 00:00:04.000
we are going to talk about
vector databases today

00:00:04.000 --> 00:00:06.000
vector databases today
"""


def test_vtt_preserves_timestamps_and_strips_markup() -> None:
    segments = parse_subtitles(VTT)
    assert [s.text for s in segments] == [
        "Welcome to the course on embeddings.",
        "Embeddings map words to vectors.",
        ">> Let's start.",
    ]
    assert segments[0].start == 1.0 and segments[0].end == 3.5
    assert segments[2].start == 62.25


def test_srt_with_hours_and_multiline_cues() -> None:
    segments = parse_subtitles(SRT)
    assert segments[1].text == "Second line continues here."
    assert segments[1].start == pytest.approx(3723.004)


def test_rolling_auto_caption_duplicates_are_collapsed() -> None:
    segments = parse_subtitles(ROLLING)
    assert [s.text for s in segments] == [
        "we are going to talk about",
        "vector databases today",
    ]


def test_no_cues_raises() -> None:
    with pytest.raises(SubtitleParseError):
        parse_subtitles("WEBVTT\n\nNOTE nothing here\n")


def test_plain_text_has_no_timestamps() -> None:
    segments = parse_plain_text("First para\nstill first.\n\nSecond para.")
    assert [s.text for s in segments] == ["First para still first.", "Second para."]
    assert all(s.start is None for s in segments)


def test_empty_plain_text_raises() -> None:
    with pytest.raises(SubtitleParseError):
        parse_plain_text("   \n\n ")
