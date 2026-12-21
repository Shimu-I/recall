from app.schemas.notes import NotesDocument
from app.services.export.common import ExportError
from app.services.export.html import render_html


def render_pdf(doc: NotesDocument) -> bytes:
    try:
        from weasyprint import HTML
    except OSError as exc:  # system libraries (Pango) missing
        raise ExportError(
            "PDF export needs the Pango library. On Ubuntu run: "
            "sudo apt install libpango-1.0-0 libpangoft2-1.0-0"
        ) from exc
    try:
        # url_fetcher is disabled: the document never needs to load anything from the network.
        return HTML(string=render_html(doc), url_fetcher=_no_fetch).write_pdf()
    except Exception as exc:
        raise ExportError("The PDF could not be rendered.") from exc


def _no_fetch(url: str, *args: object, **kwargs: object) -> dict:
    raise ValueError("External resources are not loaded during export.")
