"""Turns a report into a PDF. All text is escaped because most of it comes from users and agents."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .engine.types import CriterionStatus, EvidenceState, Report, Risk, Status

STATUS_TEXT = {
    Status.COMPLETED: "Completed",
    Status.COMPLETED_WITH_ERRORS: "Completed with errors",
    Status.PARTIAL: "Partially completed",
    Status.FAILED: "Failed",
    Status.FALSE_COMPLETION: "Reported done, but not done",
    Status.NEEDS_REVIEW: "Needs human review",
}
CRITERION_TEXT = {
    CriterionStatus.PASSED: "Passed",
    CriterionStatus.PARTIAL: "Partial",
    CriterionStatus.FAILED: "Failed",
    CriterionStatus.UNVERIFIED: "Unverified",
}
CLAIM_TEXT = {
    EvidenceState.VERIFIED: "Verified",
    EvidenceState.PARTIAL: "Partially verified",
    EvidenceState.UNVERIFIED: "Unverified",
    EvidenceState.CONTRADICTED: "Contradicted",
}
RISK_TEXT = {Risk.LOW: "Low", Risk.MEDIUM: "Medium", Risk.HIGH: "High"}
_MAX_CELL = 1_500
_MAX_BODY = 6_000


def _text(value: str, limit: int) -> str:
    cut = value if len(value) <= limit else value[:limit] + " [shortened]"
    # The built-in PDF fonts cover Western European characters only.
    printable = cut.encode("cp1252", "replace").decode("cp1252")
    return escape("".join(ch for ch in printable if ch >= " " or ch in "\n\t")).replace("\n", "<br/>")


def build_pdf(report: Report, verification_id: str) -> bytes:
    base = getSampleStyleSheet()
    body = ParagraphStyle(
        "body", parent=base["BodyText"], fontSize=9, leading=12, alignment=TA_LEFT, wordWrap="CJK"
    )
    heading = ParagraphStyle("heading", parent=base["Heading2"], fontSize=12, spaceBefore=12, spaceAfter=4)
    title = ParagraphStyle("title", parent=base["Title"], fontSize=18, alignment=TA_LEFT, spaceAfter=4)

    def para(value: str, limit: int = _MAX_CELL) -> Paragraph:
        return Paragraph(_text(value, limit) or "-", body)

    def table(rows: list[list[str]], widths: list[float]) -> Table:
        result = Table([[para(cell) for cell in row] for row in rows], colWidths=widths, repeatRows=1)
        result.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8ecea")),
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#b9c2be")),
                ]
            )
        )
        return result

    story = [
        Paragraph(_text(report.title, 200), title),
        para(
            f"{STATUS_TEXT[report.status]}. Completion score {report.completion_score} of 100. {report.summary}"
        ),
        para(f"Task ID: {report.task_id}"),
        para(f"Verification ID: {verification_id}"),
        para(f"Verified at: {report.verified_at.strftime('%Y-%m-%d %H:%M:%S')} UTC"),
        Paragraph("Original task", heading),
        para(report.original_task, _MAX_BODY),
    ]
    if report.expected_outcome:
        story += [Paragraph("Expected outcome", heading), para(report.expected_outcome, _MAX_BODY)]
    story += [Paragraph("Agent response", heading)]
    if report.agent_name:
        story.append(para(f"Agent: {report.agent_name}"))
    story.append(para(report.agent_response, _MAX_BODY))

    names = {e.id: e.name for e in report.evidence}
    story.append(Paragraph("Acceptance criteria", heading))
    if report.criteria:
        rows = [["Criterion", "Result", "Reason", "Evidence"]]
        rows += [
            [c.text, CRITERION_TEXT[c.status], c.reason, ", ".join(names.get(i, i) for i in c.evidence_ids)]
            for c in report.criteria
        ]
        story.append(table(rows, [60 * mm, 22 * mm, 55 * mm, 37 * mm]))
    else:
        story.append(para("None."))
    if report.claims:
        rows = [["Agent claim", "State", "Reason"]]
        rows += [[c.text, CLAIM_TEXT[c.state], c.reason] for c in report.claims]
        story += [Paragraph("Claims", heading), table(rows, [75 * mm, 30 * mm, 69 * mm])]
    if report.evidence:
        rows = [["Evidence", "Finding", "Problems"]]
        rows += [[e.name, e.detail, "\n".join(e.problems) or "None"] for e in report.evidence]
        story += [Paragraph("Evidence", heading), table(rows, [52 * mm, 61 * mm, 61 * mm])]
    for label, lines in (
        ("Contradictions", report.contradictions),
        (f"Risk: {RISK_TEXT[report.risk.level]}", report.risk.reasons),
        ("Next actions", report.next_actions),
    ):
        story.append(Paragraph(label, heading))
        story += [para(line) for line in lines] or [para("None.")]
    story.append(Spacer(1, 4 * mm))

    buffer = BytesIO()
    SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Verification report",
        author="AI Agent Done Checker",
    ).build(story)
    return buffer.getvalue()
