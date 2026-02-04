from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import PageBreak, Paragraph, Preformatted, SimpleDocTemplate, Spacer


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PDF_DIR = ROOT / "pdf"


@dataclass(frozen=True)
class PdfJob:
    title: str
    sources: list[Path]
    output: Path


def _styles():
    styles = getSampleStyleSheet()
    if "OdooCodeBlock" not in styles.byName:
        styles.add(
            ParagraphStyle(
                name="OdooCodeBlock",
                parent=styles["Code"],
                fontName="Courier",
                fontSize=9,
                leading=11,
                leftIndent=0.5 * cm,
                rightIndent=0.5 * cm,
                spaceBefore=6,
                spaceAfter=8,
            )
        )
    if "OdooBody" not in styles.byName:
        styles.add(
            ParagraphStyle(
                name="OdooBody",
                parent=styles["BodyText"],
                fontSize=10.5,
                leading=14,
                spaceBefore=2,
                spaceAfter=6,
            )
        )
    if "OdooBullet" not in styles.byName:
        styles.add(
            ParagraphStyle(
                name="OdooBullet",
                parent=styles["OdooBody"],
                leftIndent=0.75 * cm,
                bulletIndent=0.25 * cm,
            )
        )
    return styles


def md_to_flowables(md: str, styles) -> list:
    """
    Convertit un sous-ensemble de Markdown en flowables ReportLab.
    Support:
    - #, ##, ### headings
    - listes "- "
    - blocs ```...```
    - paragraphes
    """
    story: list = []

    in_code = False
    code_lines: list[str] = []
    para_lines: list[str] = []

    def flush_para():
        nonlocal para_lines
        text = " ".join([ln.strip() for ln in para_lines if ln.strip()])
        para_lines = []
        if not text:
            return
        # Minimal inline formatting: keep backticks as monospace-ish via escaping only
        story.append(Paragraph(escape(text), styles["OdooBody"]))

    def flush_code():
        nonlocal code_lines
        if not code_lines:
            return
        story.append(Preformatted("".join(code_lines).rstrip("\n"), styles["OdooCodeBlock"]))
        code_lines = []

    for raw in md.splitlines(keepends=True):
        line = raw.rstrip("\n")

        if line.strip().startswith("```"):
            if in_code:
                in_code = False
                flush_code()
            else:
                flush_para()
                in_code = True
                code_lines = []
            continue

        if in_code:
            code_lines.append(raw)
            continue

        if not line.strip():
            flush_para()
            story.append(Spacer(1, 6))
            continue

        if line.startswith("# "):
            flush_para()
            story.append(Paragraph(escape(line[2:].strip()), styles["Heading1"]))
            continue

        if line.startswith("## "):
            flush_para()
            story.append(Paragraph(escape(line[3:].strip()), styles["Heading2"]))
            continue

        if line.startswith("### "):
            flush_para()
            story.append(Paragraph(escape(line[4:].strip()), styles["Heading3"]))
            continue

        if line.startswith("- "):
            flush_para()
            story.append(Paragraph(escape(line[2:].strip()), styles["OdooBullet"], bulletText="•"))
            continue

        # Fallback paragraph line
        para_lines.append(line)

    flush_para()
    if in_code:
        # Unclosed fence: still render what we have
        flush_code()

    return story


def build_pdf(title: str, sources: list[Path], output: Path) -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    output.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        leftMargin=2 * cm,
        rightMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=title,
    )

    story: list = []
    styles = _styles()
    story.append(Paragraph(escape(title), styles["Title"]))
    story.append(Spacer(1, 12))

    for idx, src in enumerate(sources):
        md = src.read_text(encoding="utf-8")
        story.extend(md_to_flowables(md, styles))
        if idx != len(sources) - 1:
            story.append(PageBreak())

    doc.build(story)


def main() -> int:
    jobs: list[PdfJob] = [
        PdfJob(
            title="03 — Automatisations Odoo 19 (Studio)",
            sources=[DOCS / "03-automatisations-base_automation.md"],
            output=PDF_DIR / "03-automatisations-odoo19.pdf",
        ),
        PdfJob(
            title="04 — Actions serveur : Execute Code (Odoo 19)",
            sources=[DOCS / "04-actions-serveur-python.md"],
            output=PDF_DIR / "04-actions-serveur-odoo19.pdf",
        ),
        PdfJob(
            title="05 — Webhooks sortants (Odoo 19 Online)",
            sources=[DOCS / "05-webhooks-sortants.md"],
            output=PDF_DIR / "05-webhooks-sortants-odoo19.pdf",
        ),
        PdfJob(
            title="06 — Webhooks entrants (Odoo 19 Online)",
            sources=[DOCS / "06-webhooks-entrants.md"],
            output=PDF_DIR / "06-webhooks-entrants-odoo19.pdf",
        ),
        PdfJob(
            title="Scénarios bout-en-bout (Odoo 19 Online)",
            sources=[
                DOCS / "scenarios" / "01-webhook-in-update-sale-order-currency.md",
                DOCS / "scenarios" / "02-webhook-in-create-or-upsert-contact.md",
                DOCS / "scenarios" / "03-webhook-out-sale-order-confirmed-notify.md",
                DOCS / "scenarios" / "04-roundtrip-acknowledgement-to-odoo.md",
                DOCS / "scenarios" / "05-lead-won-to-project-template-and-notify.md",
            ],
            output=PDF_DIR / "10-scenarios-odoo19.pdf",
        ),
    ]

    missing: list[Path] = []
    for j in jobs:
        for s in j.sources:
            if not s.exists():
                missing.append(s)
    if missing:
        raise FileNotFoundError("Sources manquantes:\n" + "\n".join(str(p) for p in missing))

    for job in jobs:
        print(f"[PDF] {job.output.name}")
        build_pdf(job.title, job.sources, job.output)

    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

