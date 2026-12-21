"""HTML (used for PDF). All text is escaped; only our own tags are emitted."""

from html import escape

from app.schemas.notes import Block, NotesDocument
from app.services.export.common import (
    NO_DESCRIPTION,
    SAPPHIRE,
    SAPPHIRE_LIGHT,
    TEXT_COLOR,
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

CSS = f"""
@page {{ size: A4; margin: 22mm 18mm 22mm 18mm;
  @top-right {{ content: string(doctitle); font-size: 8pt; color: #6b7785; }}
  @bottom-center {{ content: "Page " counter(page) " of " counter(pages);
    font-size: 8pt; color: #6b7785; }} }}
html {{ font-family: "Inter", "Open Sans", "DejaVu Sans", sans-serif; font-size: 10.5pt;
  color: #{TEXT_COLOR}; line-height: 1.5; }}
h1 {{ string-set: doctitle content(); color: #{SAPPHIRE}; font-size: 20pt; margin: 0 0 4pt; }}
h2 {{ color: #{SAPPHIRE}; font-size: 14pt; margin: 18pt 0 4pt; border-bottom: 0.6pt solid #c9d6e8;
  padding-bottom: 2pt; break-after: avoid; }}
a {{ color: #{SAPPHIRE}; }}
p, ul, ol {{ margin: 4pt 0 6pt; }}
.meta {{ font-size: 9pt; color: #4a5560; margin-bottom: 8pt; }}
.range {{ font-size: 9pt; color: #4a5560; margin: 0 0 4pt; }}
table {{ border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; font-size: 9.5pt; }}
th {{ background: #{SAPPHIRE_LIGHT}; color: #{SAPPHIRE}; text-align: left; }}
th, td {{ border: 0.6pt solid #c9d6e8; padding: 3pt 5pt; vertical-align: top; overflow-wrap: anywhere; }}
tr {{ break-inside: avoid; }}
.callout {{ background: #{SAPPHIRE_LIGHT}; border-left: 3pt solid #{SAPPHIRE}; padding: 4pt 8pt;
  margin: 6pt 0; break-inside: avoid; }}
.warning {{ background: #fdf3dc; border-left-color: #b7791f; }}
.label {{ font-weight: 600; color: #{SAPPHIRE}; }}
.review {{ font-size: 8.5pt; color: #8a5a00; margin: 0 0 6pt; }}
pre {{ background: #f3f5f8; padding: 6pt; white-space: pre-wrap; font-size: 9pt; }}
"""  # noqa: E501


def _e(text: str | None) -> str:
    return escape(text or "")


def _block(block: Block) -> str:
    t = block.type
    if t == "bullets":
        body = "<ul>" + "".join(f"<li>{_e(i)}</li>" for i in block.items) + "</ul>"
    elif t == "steps":
        body = "<ol>" + "".join(f"<li>{_e(i)}</li>" for i in block.items) + "</ol>"
    elif t == "definition":
        term = f"<strong>{_e(block.term)}</strong>: " if block.term else ""
        body = f'<p class="callout">{term}{_e(block.text)}</p>'
    elif t == "highlight":
        label = "Speaker emphasized: " if block.emphasis == "explicit" else "Important: "
        body = f'<p class="callout"><span class="label">{label}</span>{_e(block.text)}</p>'
    elif t == "warning":
        body = (
            f'<p class="callout warning"><span class="label">Warning: </span>{_e(block.text)}</p>'
        )
    elif t == "example":
        body = f'<p class="callout"><span class="label">Example: </span>{_e(block.text)}</p>'
    elif t == "code":
        body = f"<pre>{_e(block.text)}</pre>"
    elif t == "table":
        head = "".join(f"<th>{_e(h)}</th>" for h in block.headers)
        rows = "".join(
            "<tr>" + "".join(f"<td>{_e(c)}</td>" for c in row) + "</tr>" for row in block.rows
        )
        body = f"<table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table>"
    else:
        body = f"<p>{_e(block.text)}</p>"
    flag = block_flag(block)
    if flag:
        body += f'<p class="review">Needs review: {_e(flag)}</p>'
    return body


def render_html(doc: NotesDocument) -> str:
    m = doc.metadata
    parts = [f"<h1>{_e(m.video_title or 'Study notes')}</h1>"]
    meta = [
        f'Video: <a href="{_e(m.video_url)}">{_e(m.video_url)}</a>',
        f"Channel: {_e(m.channel or 'Unknown')}",
        f"Duration: {_e(fmt_time(m.duration_seconds) or 'Unknown')}",
        f"Notes: {_e(mode_label(doc))}, {_e(m.detail)} detail",
        f"Model: {_e(m.model)} (prompt {_e(m.prompt_version)})",
        f"Verification: {_e(verification_label(doc))}",
    ]
    parts.append('<p class="meta">' + "<br>".join(meta) + "</p>")
    for warning in doc.warnings:
        parts.append(
            f'<p class="callout warning"><span class="label">Note: </span>{_e(warning)}</p>'
        )

    timed = [s for s in doc.sections if s.start_seconds is not None]
    if timed:
        rows = "".join(
            f'<tr><td>{_e(s.heading)}</td><td><a href="{_e(ts_link(doc, s.start_seconds))}">'
            f"{_e(section_range(s))}</a></td></tr>"
            for s in timed
        )
        parts.append(
            "<h2>Topics and timestamps</h2><table><thead><tr><th>Note topic</th>"
            f"<th>Video timestamp</th></tr></thead><tbody>{rows}</tbody></table>"
        )
    for section in doc.sections:
        parts.append(f"<h2>{_e(section.heading)}</h2>")
        if section.start_seconds is not None:
            parts.append(
                f'<p class="range">Video: <a href="{_e(ts_link(doc, section.start_seconds))}">'
                f"{_e(section_range(section))}</a></p>"
            )
        parts += [_block(b) for b in section.blocks]
    if doc.key_takeaways:
        items = "".join(f"<li>{_e(t.text)}</li>" for t in doc.key_takeaways)
        parts.append(f"<h2>Key takeaways</h2><ul>{items}</ul>")
    if doc.resources:
        rows = ""
        for r in doc.resources:
            source, link = resource_source(doc, r)
            src = f'<a href="{_e(link)}">{_e(source)}</a>' if link else _e(source)
            rows += (
                f"<tr><td>{_e(resource_label(r))}</td><td>{_e(r.context or NO_DESCRIPTION)}</td>"
                f'<td><a href="{_e(resource_href(r))}">{_e(r.url)}</a></td><td>{src}</td></tr>'
            )
        parts.append(
            "<h2>Resources and references</h2><table><thead><tr><th>Resource</th>"
            "<th>What the speaker said</th><th>Link</th><th>Source</th></tr></thead>"
            f"<tbody>{rows}</tbody></table>"
        )
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        f"<title>{_e(m.video_title or 'Study notes')}</title><style>{CSS}</style></head>"
        f"<body>{''.join(parts)}</body></html>"
    )
