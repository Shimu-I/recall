from io import BytesIO

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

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

FONT = "Calibri"


def _rgb(hex_color: str) -> RGBColor:
    return RGBColor.from_string(hex_color)


def _shade(element: OxmlElement, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element.append(shd)


def _callout(paragraph: Paragraph, fill: str, border: str) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    for key, value in (("val", "single"), ("sz", "18"), ("space", "6"), ("color", border)):
        left.set(qn(f"w:{key}"), value)
    borders.append(left)
    p_pr.append(borders)
    _shade(p_pr, fill)
    paragraph.paragraph_format.left_indent = Cm(0.3)
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(6)


def add_hyperlink(paragraph: Paragraph, url: str, text: str, bold: bool = False) -> None:
    r_id = paragraph.part.relate_to(url, RT.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), SAPPHIRE)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    props.append(color)
    props.append(underline)
    if bold:
        props.append(OxmlElement("w:b"))
    run.append(props)
    node = OxmlElement("w:t")
    node.text = text
    node.set(qn("xml:space"), "preserve")
    run.append(node)
    link.append(run)
    paragraph._p.append(link)


def _field(paragraph: Paragraph, instruction: str) -> None:
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, instruction), ("end", None)):
        if kind:
            element = OxmlElement("w:fldChar")
            element.set(qn("w:fldCharType"), kind)
        else:
            element = OxmlElement("w:instrText")
            element.set(qn("xml:space"), "preserve")
            element.text = text
        run._r.append(element)


def _style(doc: Document) -> None:
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(11)
    normal.font.color.rgb = _rgb(TEXT_COLOR)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.15
    for name, size in (("Title", 24), ("Heading 1", 17), ("Heading 2", 13)):
        style = doc.styles[name]
        style.font.name = FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = _rgb(SAPPHIRE)
        style.element.rPr.rFonts.set(qn("w:ascii"), FONT)
        style.element.rPr.rFonts.set(qn("w:hAnsi"), FONT)
    doc.styles["Heading 1"].paragraph_format.space_before = Pt(18)
    doc.styles["Heading 1"].paragraph_format.keep_with_next = True


def _table(doc: Document, headers: list[str], rows: list[list[str]], links: dict | None = None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for cell, text in zip(table.rows[0].cells, headers, strict=False):
        cell.text = ""
        run = cell.paragraphs[0].add_run(text)
        run.bold = True
        run.font.color.rgb = _rgb(SAPPHIRE)
        _shade(cell._tc.get_or_add_tcPr(), SAPPHIRE_LIGHT)
    header_props = table.rows[0]._tr.get_or_add_trPr()
    header_props.append(OxmlElement("w:tblHeader"))  # repeat header on each page
    for r, row in enumerate(rows):
        cells = table.add_row().cells
        for c, text in enumerate((row + [""] * len(headers))[: len(headers)]):
            link = (links or {}).get((r, c))
            paragraph = cells[c].paragraphs[0]
            if link:
                add_hyperlink(paragraph, link, text)
            else:
                paragraph.add_run(text)
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.space_after = Pt(2)
                for run in paragraph.runs:
                    run.font.size = Pt(9.5)
    doc.add_paragraph()
    return table


def _labelled(doc: Document, label: str, text: str, fill: str, border: str) -> None:
    paragraph = doc.add_paragraph()
    _callout(paragraph, fill, border)
    run = paragraph.add_run(f"{label} ")
    run.bold = True
    run.font.color.rgb = _rgb(border)
    paragraph.add_run(text)


def _block(doc: Document, block: Block) -> None:
    t = block.type
    if t == "bullets":
        for item in block.items:
            doc.add_paragraph(item, style="List Bullet")
    elif t == "steps":
        for n, item in enumerate(block.items, 1):
            paragraph = doc.add_paragraph(f"{n}.  {item}")
            paragraph.paragraph_format.left_indent = Cm(0.9)
            paragraph.paragraph_format.first_line_indent = Cm(-0.6)
            paragraph.paragraph_format.space_after = Pt(3)
    elif t == "definition":
        paragraph = doc.add_paragraph()
        _callout(paragraph, SAPPHIRE_LIGHT, SAPPHIRE)
        if block.term:
            paragraph.add_run(f"{block.term}: ").bold = True
        paragraph.add_run(block.text or "")
    elif t == "highlight":
        label = "Speaker emphasized:" if block.emphasis == "explicit" else "Important:"
        _labelled(doc, label, block.text or "", SAPPHIRE_LIGHT, SAPPHIRE)
    elif t == "warning":
        _labelled(doc, "Warning:", block.text or "", "FDF3DC", "B7791F")
    elif t == "example":
        _labelled(doc, "Example:", block.text or "", SAPPHIRE_LIGHT, SAPPHIRE)
    elif t == "code":
        paragraph = doc.add_paragraph()
        _shade(paragraph._p.get_or_add_pPr(), "F3F5F8")
        run = paragraph.add_run(block.text or "")
        run.font.name = "Consolas"
        run.font.size = Pt(9.5)
    elif t == "table":
        _table(doc, block.headers, block.rows)
    else:
        doc.add_paragraph(block.text or "")
    flag = block_flag(block)
    if flag:
        paragraph = doc.add_paragraph()
        run = paragraph.add_run(f"Needs review: {flag}")
        run.italic = True
        run.font.size = Pt(9)
        run.font.color.rgb = _rgb("8A5A00")


def render_docx(doc_data: NotesDocument) -> bytes:
    m = doc_data.metadata
    doc = Document()
    _style(doc)
    section = doc.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.2)
    section.top_margin = section.bottom_margin = Cm(2.2)

    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = header.add_run(m.video_title or "Study notes")
    run.font.size = Pt(8.5)
    run.font.color.rgb = _rgb("6B7785")
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for part in ("Page ", None, " of ", "numpages"):
        if part is None:
            _field(footer, "PAGE")
        elif part == "numpages":
            _field(footer, "NUMPAGES")
        else:
            footer.add_run(part)
    for run in footer.runs:
        run.font.size = Pt(8.5)

    doc.core_properties.title = m.video_title or "Study notes"
    doc.core_properties.author = "Recall"
    doc.add_paragraph(m.video_title or "Study notes", style="Title")

    meta = doc.add_paragraph()
    add_hyperlink(meta, m.video_url, m.video_url)
    for label, value in (
        ("Channel", m.channel or "Unknown"),
        ("Duration", fmt_time(m.duration_seconds) or "Unknown"),
        ("Notes", f"{mode_label(doc_data)}, {m.detail} detail"),
        ("Model", f"{m.model} (prompt {m.prompt_version})"),
        ("Verification", verification_label(doc_data)),
    ):
        meta.add_run(f"\n{label}: {value}")
    for run in meta.runs:
        run.font.size = Pt(9.5)

    for warning in doc_data.warnings:
        _labelled(doc, "Note:", warning, "FDF3DC", "B7791F")

    timed = [s for s in doc_data.sections if s.start_seconds is not None]
    if timed:
        doc.add_paragraph("Topics and timestamps", style="Heading 1")
        links = {(i, 1): ts_link(doc_data, s.start_seconds) for i, s in enumerate(timed)}
        _table(
            doc,
            ["Note topic", "Video timestamp"],
            [[s.heading, section_range(s)] for s in timed],
            links,
        )

    for sec in doc_data.sections:
        doc.add_paragraph(sec.heading, style="Heading 1")
        if sec.start_seconds is not None:
            paragraph = doc.add_paragraph()
            paragraph.add_run("Video: ").font.size = Pt(9.5)
            add_hyperlink(
                paragraph, ts_link(doc_data, sec.start_seconds) or m.video_url, section_range(sec)
            )
        for block in sec.blocks:
            _block(doc, block)

    if doc_data.key_takeaways:
        doc.add_paragraph("Key takeaways", style="Heading 1")
        for takeaway in doc_data.key_takeaways:
            doc.add_paragraph(takeaway.text, style="List Bullet")

    if doc_data.resources:
        doc.add_paragraph("Resources and references", style="Heading 1")
        rows, links = [], {}
        for i, r in enumerate(doc_data.resources):
            source, link = resource_source(doc_data, r)
            rows.append([resource_label(r), r.context or NO_DESCRIPTION, r.url, source])
            links[(i, 2)] = resource_href(r)
            if link:
                links[(i, 3)] = link
        _table(doc, ["Resource", "What the speaker said", "Link", "Source"], rows, links)

    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
