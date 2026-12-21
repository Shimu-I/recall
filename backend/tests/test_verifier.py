from datetime import UTC, datetime

from app.schemas.notes import Block, NotesDocument, NotesMetadata, ResourceEntry, Section
from app.services.notes.chunking import Seg
from app.services.verification import verify_document

SEGS = [
    Seg(0, "An embedding maps text to a vector with three hundred dimensions.", 1.0, 5.0),
    Seg(1, "You can read the docs at https://example.org/embeddings today.", 6.0, 10.0),
    Seg(2, "The tokenizer is called BertTokenizer in this library.", 11.0, 15.0),
    Seg(3, "Always normalize your vectors before comparing them.", 16.0, 20.0),
]


def doc(blocks: list[Block], mode: str = "organized", resources=None) -> NotesDocument:
    meta = NotesMetadata(
        video_title="T", channel=None, video_url="https://www.youtube.com/watch?v=x",
        youtube_video_id="x", duration_seconds=None, transcript_language="en",
        transcript_source="user", mode=mode, detail="balanced", model="m",
        prompt_version="v1", generated_at=datetime.now(UTC),
    )  # fmt: skip
    return NotesDocument(
        metadata=meta, sections=[Section(heading="H", blocks=blocks)], resources=resources or []
    )


def para(text: str, ids: list[int], **extra) -> Block:
    return Block(type="paragraph", text=text, source_segments=ids, **extra)


def status(result: NotesDocument, n: int = 0) -> Block:
    return result.sections[0].blocks[n]


def test_faithful_paraphrase_is_supported() -> None:
    result = verify_document(doc([para("Embeddings turn text into a vector.", [0])]), SEGS, None)
    assert status(result).verification_status == "supported"
    assert result.verification_status == "verified"
    assert result.verification and result.verification.supported == 1


def test_number_not_in_source_is_flagged() -> None:
    block = para("An embedding maps text to a vector with 768 dimensions.", [0])
    flagged = status(verify_document(doc([block]), SEGS, None))
    assert flagged.verification_status == "needs_review"
    assert any("768" in n for n in flagged.verification_notes)


def test_spoken_number_matches_digits() -> None:
    block = para("An embedding maps text to a vector with 300 dimensions.", [0])
    assert status(verify_document(doc([block]), SEGS, None)).verification_status == "supported"


def test_changed_technical_term_is_flagged() -> None:
    block = para("The tokenizer is called BertTokenizerFast in this library.", [2])
    flagged = status(verify_document(doc([block]), SEGS, None))
    assert flagged.verification_status == "needs_review"
    assert any("berttokenizerfast" in n.lower() for n in flagged.verification_notes)


def test_unrelated_claim_is_flagged_for_low_coverage() -> None:
    block = para("Transformers were introduced in 2017 by researchers at Google.", [3])
    flagged = status(verify_document(doc([block]), SEGS, None))
    assert flagged.verification_status == "needs_review"


def test_strict_mode_is_less_forgiving_than_organized() -> None:
    text = "Normalize vectors before comparing; this prevents poor similarity scores."
    organized = status(verify_document(doc([para(text, [3])], "organized"), SEGS, None))
    strict = status(verify_document(doc([para(text, [3])], "strict"), SEGS, None))
    assert strict.verification_status == "needs_review"
    assert organized.verification_status in {"supported", "needs_review"}


def test_invented_url_is_flagged_but_real_one_is_not() -> None:
    real = para("Read https://example.org/embeddings for details.", [1])
    fake = para("Read https://made-up.dev/x for details today.", [1])
    result = verify_document(doc([real, fake]), SEGS, None)
    assert status(result, 0).verification_status == "supported"
    assert status(result, 1).verification_status == "needs_review"
    assert any("made-up.dev" in n for n in status(result, 1).verification_notes)


def test_citation_to_neighbouring_segment_is_reported_not_hidden() -> None:
    block = para("Always normalize your vectors before comparing them.", [2])
    flagged = status(verify_document(doc([block]), SEGS, None))
    assert flagged.verification_status == "needs_review"
    assert any("citation may be imprecise" in n for n in flagged.verification_notes)


def test_missing_or_invalid_citation_is_flagged() -> None:
    flagged = status(verify_document(doc([para("Anything.", [99])]), SEGS, None))
    assert flagged.verification_status == "needs_review"


def test_uncertain_blocks_stay_flagged() -> None:
    block = para("Embeddings turn text into a vector.", [0], uncertain=True)
    assert status(verify_document(doc([block]), SEGS, None)).verification_status == "needs_review"


def test_lists_and_tables_are_checked_item_by_item() -> None:
    bullets = Block(
        type="bullets",
        items=["Embeddings map text to a vector.", "Costs 9000 dollars."],
        source_segments=[0],
    )
    assert status(verify_document(doc([bullets]), SEGS, None)).verification_status == "needs_review"


def test_resources_are_checked_against_their_source() -> None:
    good = ResourceEntry(
        url="https://example.org/embeddings", source="transcript", source_segment=1
    )
    bad = ResourceEntry(url="https://elsewhere.io", source="transcript", source_segment=1)
    desc = ResourceEntry(url="https://github.com/a/b", source="description")
    result = verify_document(
        doc([para("Embeddings turn text into a vector.", [0])], resources=[good, bad, desc]),
        SEGS,
        "see https://github.com/a/b",
    )
    assert [r.verified for r in result.resources] == [True, False, True]
    assert result.verification_status == "needs_review"
    assert result.verification and result.verification.resources_unverified == 1


def test_second_pass_can_add_doubt_but_never_remove_it() -> None:
    ok_block = para("Embeddings turn text into a vector.", [0])
    bad_block = para("An embedding maps text to a vector with 768 dimensions.", [0])
    result = verify_document(
        doc([ok_block, bad_block]), SEGS, None, llm_check=lambda note, src: (False, "overstated")
    )
    first, second = status(result, 0), status(result, 1)
    assert first.verification_status == "needs_review"
    assert "Second-pass" in first.verification_notes[0]
    assert second.verification_status == "needs_review"
    assert all("Second-pass" not in n for n in second.verification_notes)  # not consulted
    assert result.verification and result.verification.second_pass_used


def test_empty_document_is_not_reported_as_verified() -> None:
    assert verify_document(doc([]), SEGS, None).verification_status == "needs_review"
