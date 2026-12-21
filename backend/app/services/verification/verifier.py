"""Evidence verification.

Deterministic checks compare each note block with the transcript segments it cites. They catch
unsupported wording, numbers and technical terms that are not in the source, and invented URLs.
They are heuristics, not proof: a passing block is "no problem detected", and anything doubtful
is flagged for human review rather than silently trusted.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from app.schemas.notes import (
    Block,
    GenerationMode,
    NotesDocument,
    ResourceEntry,
    VerificationSummary,
)
from app.services.notes.chunking import Seg
from app.services.notes.resources import extract_urls

MIN_COVERAGE: dict[GenerationMode, float] = {"strict": 0.85, "organized": 0.6}

_STOP_TEXT = (
    "that this with from have been were will would could should their there about which what "
    "when where while into your they them then than these those also just like some such very "
    "more most much many each over only other because being does doing done make made well "
    "still even"
)
STOPWORDS = frozenset(_STOP_TEXT.split())
NUMBER_WORDS = {
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12",
    "twenty": "20", "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100",
    "thousand": "1000", "million": "1000000",
}  # fmt: skip
MULTIPLIERS = {"hundred": 100, "thousand": 1000, "million": 1000000}
WORD_RE = re.compile(r"[\w][\w'.-]*", re.UNICODE)
NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
SUFFIXES = ("ing", "ed", "es", "ly", "s")

LlmCheck = Callable[[str, str], tuple[bool, str]]


@dataclass(frozen=True)
class BlockText:
    units: list[str]

    @property
    def joined(self) -> str:
        return " ".join(self.units)


def _stem(word: str) -> str:
    changed = True
    while changed:
        changed = False
        for suffix in SUFFIXES:
            if word.endswith(suffix) and len(word) - len(suffix) >= 4:
                word = word[: -len(suffix)]
                changed = True
                break
    return word


def _content_tokens(text: str) -> set[str]:
    tokens = set()
    for raw in WORD_RE.findall(text.lower()):
        word = raw.strip(".'-")
        if len(word) >= 4 and word not in STOPWORDS and not word.isdigit():
            tokens.add(_stem(word))
    return tokens


def _numbers(text: str) -> set[str]:
    found = {n.replace(",", "") for n in NUMBER_RE.findall(text)}
    words = WORD_RE.findall(text.lower())
    for i, word in enumerate(words):
        if word in NUMBER_WORDS:
            found.add(NUMBER_WORDS[word])
            following = words[i + 1] if i + 1 < len(words) else ""
            if following in MULTIPLIERS and NUMBER_WORDS[word].isdigit():
                found.add(str(int(NUMBER_WORDS[word]) * MULTIPLIERS[following]))
    return found


def _technical_terms(text: str) -> set[str]:
    terms = set()
    for word in re.findall(r"[A-Za-z][\w.-]*\w", text):
        if (
            "_" in word
            or re.search(r"[a-z][A-Z]", word)
            or re.search(r"[A-Za-z]\d|\d[A-Za-z]", word)
            or (word.isupper() and len(word) >= 3)
            or re.fullmatch(r"[a-z]+\.[a-z]{1,4}", word)
        ):
            terms.add(word.lower())
    return terms


def block_units(block: Block) -> BlockText:
    units: list[str] = []
    if block.text:
        units.append(block.text)
    if block.term:
        units.append(block.term)
    units += [i for i in block.items if i.strip()]
    units += [h for h in block.headers if h.strip()]
    units += [cell for row in block.rows for cell in row if cell.strip()]
    return BlockText(units)


def _check_text(text: str, source: str, mode: GenerationMode) -> tuple[float, list[str]]:
    """Return (coverage, problems) for one piece of note text against its source text."""
    problems: list[str] = []
    unit_tokens = _content_tokens(text)
    source_tokens = _content_tokens(source)
    coverage = 1.0 if not unit_tokens else len(unit_tokens & source_tokens) / len(unit_tokens)
    missing_numbers = sorted(_numbers(text) - _numbers(source))
    if missing_numbers:
        problems.append(
            f"Number(s) not found in the cited transcript: {', '.join(missing_numbers)}."
        )
    source_lower = source.lower()
    missing_terms = sorted(t for t in _technical_terms(text) if t not in source_lower)
    if missing_terms:
        problems.append(
            f"Technical term(s) not found in the cited transcript: {', '.join(missing_terms)}."
        )
    if coverage < MIN_COVERAGE[mode]:
        problems.append(
            f"Only {coverage:.0%} of the key words appear in the cited transcript segments."
        )
    return coverage, problems


def verify_block(
    block: Block,
    by_id: dict[int, Seg],
    mode: GenerationMode,
    known_urls: set[str],
    llm_check: LlmCheck | None,
) -> Block:
    notes: list[str] = []
    cited = [by_id[i] for i in block.source_segments if i in by_id]
    if not cited:
        notes.append("No valid transcript segment is cited for this block.")
        return block.model_copy(
            update={"verification_status": "needs_review", "verification_notes": notes}
        )

    source = " ".join(s.text for s in cited)
    text = block_units(block).joined
    _, problems = _check_text(text, source, mode)

    if problems:
        # Models often cite a neighbouring segment. Say so instead of hiding the problem.
        near_ids = {i + d for i in block.source_segments for d in (-1, 0, 1)}
        wider = " ".join(by_id[i].text for i in sorted(near_ids) if i in by_id)
        _, wider_problems = _check_text(text, wider, mode)
        if not wider_problems:
            notes.append(
                "Supported only by segments next to the cited ones; the citation may be imprecise."
            )
        else:
            notes += problems

    for url in extract_urls(text):
        if url.lower() not in known_urls:
            notes.append(f"URL not found in the transcript or description: {url}.")

    if block.uncertain:
        notes.append("The model marked this statement as uncertain.")

    if not notes and llm_check is not None:
        ok, reason = llm_check(text, source)
        if not ok:
            notes.append(f"Second-pass model check disagreed: {reason}")

    status = "needs_review" if notes else "supported"
    return block.model_copy(update={"verification_status": status, "verification_notes": notes})


def verify_resources(
    resources: list[ResourceEntry], by_id: dict[int, Seg], description: str | None
) -> list[ResourceEntry]:
    checked: list[ResourceEntry] = []
    for entry in resources:
        if entry.source == "transcript" and entry.source_segment is not None:
            seg = by_id.get(entry.source_segment)
            ok = bool(seg and entry.url.lower() in seg.text.lower())
        else:
            ok = entry.url.lower() in (description or "").lower()
        checked.append(entry.model_copy(update={"verified": ok}))
    return checked


def verify_document(
    document: NotesDocument,
    segments: list[Seg],
    description: str | None,
    llm_check: LlmCheck | None = None,
) -> NotesDocument:
    by_id = {s.index: s for s in segments}
    mode = document.metadata.mode
    known_urls = {u.lower() for s in segments for u in extract_urls(s.text)} | {
        u.lower() for u in extract_urls(description or "")
    }
    known_urls |= {r.url.lower() for r in document.resources}

    sections = [
        section.model_copy(
            update={
                "blocks": [
                    verify_block(b, by_id, mode, known_urls, llm_check) for b in section.blocks
                ]
            }
        )
        for section in document.sections
    ]
    resources = verify_resources(document.resources, by_id, description)
    blocks = [b for s in sections for b in s.blocks]
    flagged = sum(1 for b in blocks if b.verification_status == "needs_review")
    bad_resources = sum(1 for r in resources if r.verified is False)
    summary = VerificationSummary(
        blocks=len(blocks),
        supported=len(blocks) - flagged,
        needs_review=flagged,
        resources_checked=len(resources),
        resources_unverified=bad_resources,
        second_pass_used=llm_check is not None,
    )
    status = "needs_review" if (flagged or bad_resources or not blocks) else "verified"
    return document.model_copy(
        update={
            "sections": sections,
            "resources": resources,
            "verification": summary,
            "verification_status": status,
        }
    )
