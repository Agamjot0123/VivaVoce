"""Report PDF via WeasyPrint when its system libraries load (D09)."""
from functools import lru_cache
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.schemas.product import ReportOut

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"
_env = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html"]))
CATEGORY_LABEL = {"design": "Design", "walkthrough": "Walkthrough", "tradeoff": "Trade-offs", "failure": "Failure modes"}


@lru_cache
def pdf_available() -> bool:
    try:
        import weasyprint  # noqa: F401
        return True
    except Exception:  # noqa: BLE001 — missing pango etc.
        return False


def render_html(report: ReportOut) -> str:
    return _env.get_template("viva_report.html").render(r=report, labels=CATEGORY_LABEL)


def render_pdf(report: ReportOut) -> bytes:
    from weasyprint import HTML
    return HTML(string=render_html(report)).write_pdf()
