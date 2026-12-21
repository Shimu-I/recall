from typing import Any

import pytest

from app.core.config import Settings
from app.services.llm import LlmOutputError
from app.services.notes.chunking import Seg
from app.services.notes.pipeline import (
    GenerationParams,
    Hooks,
    JobCancelledError,
    NotesPipeline,
    SourceInfo,
)
from tests.fakes import FakeLlm

SOURCE = SourceInfo(
    "T", "C", "https://www.youtube.com/watch?v=x", "x", 60, "see https://d.dev", "en", "user"
)
PARAMS = GenerationParams("organized", "balanced", "fake-model")
SEGS = [
    Seg(0, "An embedding maps text to a vector.", 1.0, 5.0),
    Seg(1, "Docs at https://example.org/e", 6.0, 10.0),
    Seg(2, "Tokenize then run the model.", 11.0, 15.0),
]


def hooks(cancel: bool = False) -> tuple[Hooks, dict[str, Any]]:
    seen: dict[str, Any] = {"stages": [], "saved": 0}
    return (
        Hooks(
            on_stage=lambda s, c, t: seen["stages"].append((s, c, t)),
            save_checkpoint=lambda _d: seen.__setitem__("saved", seen["saved"] + 1),
            is_cancelled=lambda: cancel,
        ),
        seen,
    )


def pipeline(llm: FakeLlm) -> NotesPipeline:
    return NotesPipeline(llm, Settings(chunk_target_words=1000))


def test_pipeline_builds_sourced_sections_and_drops_bad_references() -> None:
    llm = FakeLlm()
    h, seen = hooks()
    doc = pipeline(llm).run(source=SOURCE, segments=SEGS, params=PARAMS, checkpoint={}, hooks=h)
    assert [s.heading for s in doc.sections] == ["Embeddings", "Embedding workflow"]
    for section in doc.sections:
        assert section.blocks, "every section keeps its sourced block"
        for block in section.blocks:
            assert block.source_segments and all(i in {0, 1, 2} for i in block.source_segments)
    assert doc.sections[0].start_seconds == 1.0 and doc.sections[0].end_seconds == 5.0
    assert any("unusable or unsourced" in w for w in doc.warnings)
    assert doc.metadata.model == "fake-model" and doc.metadata.prompt_version == "v1"
    assert doc.verification_status == "not_verified"
    assert [r.url for r in doc.resources] == ["https://example.org/e"]
    assert {s[0] for s in seen["stages"]} == {"extracting_information", "generating_notes"}


def test_description_links_are_opt_in_and_kept_separate() -> None:
    h, _ = hooks()
    params = GenerationParams("organized", "balanced", "fake-model", include_description_links=True)
    doc = pipeline(FakeLlm()).run(
        source=SOURCE, segments=SEGS, params=params, checkpoint={}, hooks=h
    )
    by_source = {r.url: r.source for r in doc.resources}
    assert by_source == {"https://example.org/e": "transcript", "https://d.dev": "description"}


def test_invalid_json_is_retried_then_succeeds() -> None:
    llm = FakeLlm()
    llm.bad_replies = 2
    h, _ = hooks()
    doc = pipeline(llm).run(source=SOURCE, segments=SEGS, params=PARAMS, checkpoint={}, hooks=h)
    assert doc.sections
    assert "not valid" in llm.calls[1]["user"]


def test_persistently_invalid_json_raises_clear_error() -> None:
    llm = FakeLlm()
    llm.bad_replies = 99
    h, _ = hooks()
    with pytest.raises(LlmOutputError):
        pipeline(llm).run(source=SOURCE, segments=SEGS, params=PARAMS, checkpoint={}, hooks=h)
    assert len(llm.calls) == 3


def test_checkpoint_skips_finished_work() -> None:
    llm = FakeLlm()
    checkpoint: dict[str, Any] = {}
    h, _ = hooks()
    pipeline(llm).run(source=SOURCE, segments=SEGS, params=PARAMS, checkpoint=checkpoint, hooks=h)
    first_calls = len(llm.calls)
    pipeline(llm).run(source=SOURCE, segments=SEGS, params=PARAMS, checkpoint=checkpoint, hooks=h)
    assert len(llm.calls) == first_calls


def test_cancellation_stops_before_calling_the_model() -> None:
    llm = FakeLlm()
    h, _ = hooks(cancel=True)
    with pytest.raises(JobCancelledError):
        pipeline(llm).run(source=SOURCE, segments=SEGS, params=PARAMS, checkpoint={}, hooks=h)
    assert llm.calls == []


def test_strict_and_organized_use_different_instructions() -> None:
    llm = FakeLlm()
    h, _ = hooks()
    strict = GenerationParams("strict", "concise", "fake-model")
    pipeline(llm).run(source=SOURCE, segments=SEGS, params=strict, checkpoint={}, hooks=h)
    section_prompts = [c["system"] for c in llm.calls if "STRICT EXTRACTION" in c["system"]]
    assert section_prompts and "ORGANIZED STUDY NOTES" not in section_prompts[0]
