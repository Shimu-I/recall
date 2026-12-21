import zipfile
from datetime import UTC, datetime
from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfReader

from app.schemas.notes import (
    Block,
    NotesDocument,
    NotesMetadata,
    ResourceEntry,
    Section,
    Takeaway,
)
from app.services.export import render_docx, render_html, render_markdown, render_pdf, safe_filename

URL = "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
TITLE = "Intro <script>alert(1)</script> to embeddings"


def blk(type_: str, **kw) -> Block:
    return Block(type=type_, source_segments=[0], **kw)


def make_doc(title: str = TITLE, repeat: int = 1) -> NotesDocument:
    blocks = [
        blk("paragraph", text="Plain paragraph with a | pipe."),
        blk("bullets", items=["First point", "Second point"]),
        blk("steps", items=["Tokenize", "Run the model"]),
        blk("definition", term="Embedding", text="A vector for text."),
        blk("highlight", text="Always normalize.", emphasis="explicit"),
        blk("highlight", text="Vectors matter.", emphasis="extracted"),
        blk("warning", text="Do not mix models."),
        blk("example", text="Cats and dogs."),
        blk("code", text="vec = model(text)"),
        blk("table", headers=["Model", "Size"], rows=[["A|x", "1B"], ["B", "3B"]]),
        blk(
            "paragraph",
            text="Costs 500 dollars.",
            verification_status="needs_review",
            verification_notes=["Number(s) not found in the cited transcript: 500."],
        ),
    ]
    sections = [
        Section(
            heading=f"Topic {i}", start_seconds=83 + i * 60, end_seconds=140 + i * 60, blocks=blocks
        )
        for i in range(repeat)
    ]
    meta = NotesMetadata(
        video_title=title, channel="Study Channel", video_url=URL,
        youtube_video_id="dQw4w9WgXcQ", duration_seconds=3723, transcript_language="en",
        transcript_source="youtube_manual", mode="organized", detail="balanced", model="m",
        prompt_version="v1", generated_at=datetime.now(UTC),
    )  # fmt: skip
    return NotesDocument(
        metadata=meta,
        sections=sections,
        key_takeaways=[Takeaway(text="Normalize first.", source_segments=[0])],
        resources=[
            ResourceEntry(
                url="https://example.org/docs", source="transcript", timestamp_seconds=12,
                source_segment=1, context="Check the docs at https://example.org/docs",
            ),
            ResourceEntry(url="github.com/example/repo", source="description"),
        ],
        warnings=["No notes could be produced for part of the video."],
        verification_status="needs_review",
    )  # fmt: skip


def test_markdown_structure_links_and_honesty() -> None:
    md = render_markdown(make_doc())
    assert md.startswith("# Intro <script>")
    assert "| Note topic | Video timestamp |" in md
    assert f"[01:23\u201302:20]({URL}&t=83s)" in md
    assert "1. Tokenize" in md and "- First point" in md
    assert "> **Speaker emphasized:** Always normalize." in md
    assert "> **Important:** Vectors matter." in md
    assert "> **Warning:** Do not mix models." in md
    assert "```\nvec = model(text)\n```" in md
    assert "| Model | Size |" in md
    assert "| A\\|x | 1B |" in md  # pipes in table cells never break layout
    assert "*Needs review: Number(s) not found" in md
    assert "| Resource | What the speaker said | Link | Source |" in md
    assert "Description not provided in the transcript." in md  # for the description-only link
    assert f"[Transcript at 00:12]({URL}&t=12s)" in md
    assert "(https://github.com/example/repo)" in md  # bare domains get a working href
    assert "## Key takeaways" in md


def test_html_escapes_all_text() -> None:
    html = render_html(make_doc())
    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert 'href="https://github.com/example/repo"' in html
    assert "counter(page)" in html  # page numbers


def test_pdf_is_valid_multi_page_with_links() -> None:
    pdf = render_pdf(make_doc(repeat=12))
    assert pdf.startswith(b"%PDF") and pdf.rstrip().endswith(b"%%EOF")
    reader = PdfReader(BytesIO(pdf))
    assert len(reader.pages) >= 2
    text = " ".join(page.extract_text() for page in reader.pages)
    assert "Page 1 of" in text and "Topic 0" in text
    uris = {
        str(a.get_object()["/A"]["/URI"])
        for page in reader.pages
        for a in page.get("/Annots", [])
        if "/A" in a.get_object()
    }
    assert "https://example.org/docs" in uris and f"{URL}&t=83s" in uris


def test_pdf_ignores_external_resources() -> None:
    doc = make_doc(
        title='<img src="http://127.0.0.1:1/x.png"><link rel=stylesheet href=http://127.0.0.1:1/a.css>'
    )
    assert render_pdf(doc).startswith(b"%PDF")  # rendered as text, nothing fetched


def test_docx_headings_tables_links_and_page_numbers() -> None:
    data = render_docx(make_doc())
    assert zipfile.is_zipfile(BytesIO(data))
    doc = Document(BytesIO(data))
    heading_texts = [p.text for p in doc.paragraphs if p.style.name == "Heading 1"]
    assert heading_texts[:2] == ["Topics and timestamps", "Topic 0"]
    assert "Resources and references" in heading_texts and "Key takeaways" in heading_texts
    assert len(doc.tables) == 3  # timestamps, the note's own table, resources
    rels = " ".join(r.target_ref for r in doc.part.rels.values() if r.is_external)
    assert f"{URL}&t=83s" in rels and "https://github.com/example/repo" in rels
    footer_xml = doc.sections[0].footer._element.xml
    assert "PAGE" in footer_xml and "NUMPAGES" in footer_xml
    assert TITLE in doc.sections[0].header.paragraphs[0].text
    body = "\n".join(p.text for p in doc.paragraphs)
    assert "Needs review: Number(s) not found" in body
    assert "Description not provided" in "\n".join(
        c.text for t in doc.tables for r in t.rows for c in r.cells
    )
    title_style = doc.styles["Heading 1"]
    assert str(title_style.font.color.rgb) == "1F4E8C"


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Intro to embeddings!", "intro-to-embeddings-notes"),
        ("../../etc/passwd", "etc-passwd-notes"),
        ("日本語", "notes-notes"),
        (None, "notes-notes"),
        ("a" * 200, "a" * 60 + "-notes"),
    ],
)
def test_safe_filename(title: str | None, expected: str) -> None:
    assert safe_filename(title) == expected
