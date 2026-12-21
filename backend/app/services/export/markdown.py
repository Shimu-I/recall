from app.schemas.notes import Block, NotesDocument
from app.services.export.common import (
    NO_DESCRIPTION,
    block_flag,
    fmt_time,
    mode_label,
    resource_href,
    resource_label,
    resource_source,
    section_range,
    ts_link,
    verification_label,
)


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _table(headers: list[str], rows: list[list[str]]) -> list[str]:
    width = len(headers)
    lines = [
        "| " + " | ".join(_cell(h) for h in headers) + " |",
        "| " + " | ".join("---" for _ in headers) + " |",
    ]
    for row in rows:
        padded = (row + [""] * width)[:width]
        lines.append("| " + " | ".join(_cell(c) for c in padded) + " |")
    return lines


def _quote(label: str, text: str) -> list[str]:
    return [f"> **{label}** {text}".rstrip()]


def _block(block: Block) -> list[str]:
    t = block.type
    if t == "bullets":
        lines = [f"- {i}" for i in block.items]
    elif t == "steps":
        lines = [f"{n}. {i}" for n, i in enumerate(block.items, 1)]
    elif t == "definition":
        lines = [f"**{block.term}**: {block.text}" if block.term else f"{block.text}"]
    elif t == "highlight":
        label = "Speaker emphasized:" if block.emphasis == "explicit" else "Important:"
        lines = _quote(label, block.text or "")
    elif t == "warning":
        lines = _quote("Warning:", block.text or "")
    elif t == "example":
        lines = _quote("Example:", block.text or "")
    elif t == "code":
        lines = ["```", block.text or "", "```"]
    elif t == "table":
        lines = _table(block.headers, block.rows)
    else:
        lines = [block.text or ""]
    flag = block_flag(block)
    if flag:
        lines += ["", f"*Needs review: {flag}*"]
    return lines


def render_markdown(doc: NotesDocument) -> str:
    m = doc.metadata
    out: list[str] = [f"# {m.video_title or 'Study notes'}", ""]
    meta = [
        ("Video", f"[{m.video_url}]({m.video_url})"),
        ("Channel", m.channel or "Unknown"),
        ("Duration", fmt_time(m.duration_seconds) or "Unknown"),
        ("Transcript", f"{m.transcript_source.replace('_', ' ')}"
         + (f" ({m.transcript_language})" if m.transcript_language else "")),
        ("Notes mode", f"{mode_label(doc)}, {m.detail} detail"),
        ("Model", f"{m.model} (prompt {m.prompt_version})"),
        ("Verification", verification_label(doc)),
    ]  # fmt: skip
    out += [f"- **{k}:** {v}" for k, v in meta] + [""]
    for warning in doc.warnings:
        out += [f"> **Note:** {warning}", ""]

    timed = [s for s in doc.sections if s.start_seconds is not None]
    if timed:
        out += ["## Topics and timestamps", ""]
        rows = [
            [s.heading, f"[{section_range(s)}]({ts_link(doc, s.start_seconds)})"] for s in timed
        ]
        out += _table(["Note topic", "Video timestamp"], rows) + [""]

    for section in doc.sections:
        out += [f"## {section.heading}", ""]
        if section.start_seconds is not None:
            out += [
                f"*Video: [{section_range(section)}]({ts_link(doc, section.start_seconds)})*",
                "",
            ]
        for block in section.blocks:
            out += _block(block) + [""]

    if doc.key_takeaways:
        out += ["## Key takeaways", ""] + [f"- {t.text}" for t in doc.key_takeaways] + [""]

    if doc.resources:
        out += ["## Resources and references", ""]
        rows = []
        for r in doc.resources:
            source, link = resource_source(doc, r)
            rows.append(
                [
                    resource_label(r),
                    r.context or NO_DESCRIPTION,
                    f"[{r.url}]({resource_href(r)})",
                    f"[{source}]({link})" if link else source,
                ]
            )
        out += _table(["Resource", "What the speaker said", "Link", "Source"], rows) + [""]
    return "\n".join(out).rstrip() + "\n"
