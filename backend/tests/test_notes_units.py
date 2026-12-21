from app.services.notes.chunking import Seg, make_chunks
from app.services.notes.resources import extract_urls, resources_from_transcript


def segs(n: int, words: int = 10) -> list[Seg]:
    return [
        Seg(i, " ".join(f"w{i}" for _ in range(words)), float(i), float(i + 1)) for i in range(n)
    ]


def test_chunks_keep_order_and_never_split_segments() -> None:
    chunks = make_chunks(segs(10), target_words=30, overlap_segments=0)
    flat = [s.index for c in chunks for s in c.segments]
    assert flat == list(range(10))
    assert all(c.words <= 30 for c in chunks)


def test_chunks_overlap_repeats_tail_and_marks_it() -> None:
    chunks = make_chunks(segs(10), target_words=30, overlap_segments=1)
    assert len(chunks) > 1
    second = chunks[1]
    assert second.overlap == 1
    assert second.segments[0].index == chunks[0].segments[-1].index


def test_single_oversized_segment_is_still_emitted() -> None:
    chunks = make_chunks(segs(1, words=500), target_words=30, overlap_segments=2)
    assert len(chunks) == 1 and chunks[0].segments[0].index == 0


def test_empty_transcript_has_no_chunks() -> None:
    assert make_chunks([], 30, 2) == []


def test_url_extraction_is_verbatim_and_trims_punctuation() -> None:
    text = (
        "See https://github.com/a/b, and docs.python.org/3/ or www.example.com. Email me@site.com"
    )
    assert extract_urls(text) == [
        "https://github.com/a/b",
        "www.example.com",
        "docs.python.org/3/",
    ]


def test_no_urls_means_no_resources() -> None:
    assert resources_from_transcript(segs(3)) == []


def test_resources_dedupe_and_keep_first_timestamp() -> None:
    items = [
        Seg(0, "Go to https://a.dev/x now", 5.0, 6.0),
        Seg(1, "again https://a.dev/x", 9.0, 10.0),
    ]
    found = resources_from_transcript(items)
    assert len(found) == 1
    assert found[0].mentions == 2 and found[0].timestamp_seconds == 5.0
    assert found[0].description is None
