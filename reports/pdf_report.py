from io import BytesIO
import json
from datetime import datetime

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    KeepTogether
)
from xml.sax.saxutils import escape


# ==========================================
# COLORS
# ==========================================

PRIMARY = colors.HexColor("#3730A3")
SECONDARY = colors.HexColor("#6366F1")
ACCENT = colors.HexColor("#818CF8")

LIGHT_BG = colors.HexColor("#EEF2FF")
LIGHTER_BG = colors.HexColor("#F8FAFC")

GREEN = colors.HexColor("#15803D")
LIGHT_GREEN = colors.HexColor("#DCFCE7")

RED = colors.HexColor("#DC2626")
LIGHT_RED = colors.HexColor("#FEE2E2")

DARK = colors.HexColor("#1E293B")
GRAY = colors.HexColor("#64748B")
BORDER = colors.HexColor("#E2E8F0")

WHITE = colors.white


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def safe_text(value):

    if value is None:
        return "N/A"

    if isinstance(value, str):

        value = value.strip()

        if value.lower() in ["null", "none", ""]:
            return "N/A"

        return value

    return str(value)


def get_details(candidate):

    details = candidate.get("details", {})

    if isinstance(details, str):

        try:
            details = json.loads(details)

        except (json.JSONDecodeError, TypeError):
            details = {}

    if not isinstance(details, dict):
        details = {}

    return details


def get_score(candidate):

    try:
        return float(candidate.get("score", 0) or 0)

    except (ValueError, TypeError):
        return 0.0


def resolve_job_title(candidate, details):

    job_title = candidate.get("job_title")

    if job_title and str(job_title).strip().lower() not in [
        "n/a", "none", "null"
    ]:
        return job_title

    job_title = details.get("job_title")

    if job_title and str(job_title).strip().lower() not in [
        "n/a", "none", "null"
    ]:
        return job_title

    job_id = candidate.get("job_id")

    if job_id is not None:

        try:

            from database.db_manager import get_all_job_descriptions

            jobs = get_all_job_descriptions()

            for job in jobs:

                if str(job.get("id")) == str(job_id):
                    return job.get("title", "N/A")

        except Exception as error:

            print(f"Could not retrieve job title: {error}")

    return "N/A"


def format_item(item):

    if isinstance(item, dict):

        result = []

        for key, value in item.items():

            if value is None or value == "":
                continue

            label = str(key).replace("_", " ").title()

            if isinstance(value, list):

                value = ", ".join(
                    safe_text(x) for x in value
                )

            elif isinstance(value, dict):

                value = "; ".join(
                    f"{k}: {safe_text(v)}"
                    for k, v in value.items()
                )

            result.append(
                f"<b>{escape(label)}:</b> "
                f"{escape(safe_text(value))}"
            )

        return "<br/>".join(result) if result else "N/A"

    return escape(safe_text(item))


def normalize_list(value):

    if value is None:
        return []

    if isinstance(value, str):
        return [value]

    if isinstance(value, list):
        return value

    return [value]


# ==========================================
# PDF FOOTER
# ==========================================

def add_page_footer(canvas, document):

    canvas.saveState()

    page_width, page_height = A4

    canvas.setStrokeColor(BORDER)

    canvas.setLineWidth(0.7)

    canvas.line(
        1.7 * cm,
        1.45 * cm,
        page_width - 1.7 * cm,
        1.45 * cm
    )

    canvas.setFont("Helvetica-Bold", 8)

    canvas.setFillColor(PRIMARY)

    canvas.drawString(
        1.7 * cm,
        1.05 * cm,
        "AI RECRUITMENT SYSTEM"
    )

    canvas.setFont("Helvetica", 8)

    canvas.setFillColor(GRAY)

    canvas.drawRightString(
        page_width - 1.7 * cm,
        1.05 * cm,
        f"Page {document.page}"
    )

    canvas.restoreState()


# ==========================================
# SECTION BUILDER
# ==========================================

def add_section(story, title, value, styles):

    if value is None or value == "":
        return

    if isinstance(value, list) and not value:
        return

    if isinstance(value, dict) and not value:
        return

    content = []

    heading = Paragraph(
        escape(title.upper()),
        styles["SectionHeading"]
    )

    content.append(heading)

    content.append(
        HRFlowable(
            width="100%",
            thickness=0.8,
            color=BORDER,
            spaceAfter=5
        )
    )

    if isinstance(value, list):

        for item in value:

            if item is None:
                continue

            content.append(
                Paragraph(
                    f"<font color='#6366F1'>●</font> "
                    f"{format_item(item)}",
                    styles["BodyCustom"]
                )
            )

            content.append(Spacer(1, 3))

    elif isinstance(value, dict):

        for key, item in value.items():

            if item is None or item == "":
                continue

            label = str(key).replace("_", " ").title()

            if isinstance(item, list):

                item = ", ".join(
                    safe_text(x) for x in item
                )

            content.append(
                Paragraph(
                    f"<b>{escape(label)}:</b> "
                    f"{escape(safe_text(item))}",
                    styles["BodyCustom"]
                )
            )

    else:

        content.append(
            Paragraph(
                escape(safe_text(value)),
                styles["BodyCustom"]
            )
        )

    # Avoid forcing long sections onto a separate page.
    story.extend(content)

    story.append(Spacer(1, 5))


# ==========================================
# MAIN PDF FUNCTION
# ==========================================

def create_candidate_pdf(candidate):

    buffer = BytesIO()

    document = SimpleDocTemplate(

        buffer,

        pagesize=A4,

        rightMargin=1.7 * cm,
        leftMargin=1.7 * cm,

        topMargin=1.2 * cm,
        bottomMargin=2 * cm
    )

    styles = getSampleStyleSheet()

    # ======================================
    # CUSTOM STYLES
    # ======================================

    styles.add(

        ParagraphStyle(
            name="MainTitle",
            fontName="Helvetica-Bold",
            fontSize=21,
            leading=25,
            alignment=TA_CENTER,
            textColor=PRIMARY,
            spaceAfter=3
        )
    )

    styles.add(

        ParagraphStyle(
            name="Subtitle",
            fontName="Helvetica",
            fontSize=8,
            leading=11,
            alignment=TA_CENTER,
            textColor=GRAY,
            spaceAfter=7
        )
    )

    styles.add(

        ParagraphStyle(
            name="CandidateName",
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            alignment=TA_CENTER,
            textColor=DARK,
            spaceAfter=3
        )
    )

    styles.add(

        ParagraphStyle(
            name="JobTitle",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            alignment=TA_CENTER,
            textColor=SECONDARY,
            spaceAfter=8
        )
    )

    styles.add(

        ParagraphStyle(
            name="SectionHeading",
            fontName="Helvetica-Bold",
            fontSize=10,
            leading=13,
            textColor=PRIMARY,
            spaceBefore=7,
            spaceAfter=4
        )
    )

    styles.add(

        ParagraphStyle(
            name="BodyCustom",
            fontName="Helvetica",
            fontSize=8.5,
            leading=11.5,
            textColor=DARK,
            alignment=TA_LEFT,
            spaceAfter=2
        )
    )

    styles.add(

        ParagraphStyle(
            name="SmallCustom",
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=GRAY
        )
    )

    styles.add(

        ParagraphStyle(
            name="MetaText",
            fontName="Helvetica",
            fontSize=7.5,
            leading=10,
            textColor=GRAY,
            alignment=TA_CENTER
        )
    )

    story = []

    # ======================================
    # CANDIDATE DATA
    # ======================================

    details = get_details(candidate)

    score = get_score(candidate)

    candidate_name = (
        candidate.get("name")
        or details.get("full_name")
        or "Unknown Candidate"
    )

    candidate_email = details.get("email")

    candidate_phone = details.get("phone")

    candidate_job = resolve_job_title(
        candidate,
        details
    )

    file_name = candidate.get(
        "file_name",
        "N/A"
    )

    evaluation_level = candidate.get(
        "level",
        "N/A"
    )

    candidate_id = candidate.get(
        "id",
        "N/A"
    )

    report_date = datetime.now().strftime(
        "%d %B %Y | %I:%M %p"
    )

    # ======================================
    # HEADER
    # ======================================

    header = Table(

        [[
            Paragraph(
                "AI RECRUITMENT SYSTEM",
                styles["MainTitle"]
            )
        ]],

        colWidths=[17.6 * cm]
    )

    header.setStyle(

        TableStyle([

            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),

            ("BOX", (0, 0), (-1, -1), 1, PRIMARY),

            ("TOPPADDING", (0, 0), (-1, -1), 12),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),

            ("LEFTPADDING", (0, 0), (-1, -1), 8),

            ("RIGHTPADDING", (0, 0), (-1, -1), 8)

        ])
    )

    story.append(header)

    story.append(Spacer(1, 5))

    story.append(
        Paragraph(
            "INTELLIGENT CANDIDATE EVALUATION REPORT",
            styles["Subtitle"]
        )
    )

    story.append(
        Paragraph(
            escape(safe_text(candidate_name)),
            styles["CandidateName"]
        )
    )

    story.append(
        Paragraph(
            escape(safe_text(candidate_job)),
            styles["JobTitle"]
        )
    )

    # ======================================
    # REPORT METADATA
    # ======================================

    metadata = Table(

        [[

            Paragraph(
                f"<b>Candidate ID</b><br/>{escape(safe_text(candidate_id))}",
                styles["MetaText"]
            ),

            Paragraph(
                f"<b>Report Date</b><br/>{escape(report_date)}",
                styles["MetaText"]
            ),

            Paragraph(
                f"<b>Evaluation Level</b><br/>{escape(safe_text(evaluation_level))}",
                styles["MetaText"]
            )

        ]],

        colWidths=[
            5.85 * cm,
            5.85 * cm,
            5.85 * cm
        ]
    )

    metadata.setStyle(

        TableStyle([

            ("BACKGROUND", (0, 0), (-1, -1), LIGHTER_BG),

            ("BOX", (0, 0), (-1, -1), 0.6, BORDER),

            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),

            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

            ("TOPPADDING", (0, 0), (-1, -1), 7),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)

        ])
    )

    story.append(metadata)

    story.append(Spacer(1, 8))

    # ======================================
    # MATCH SCORE CARD
    # ======================================

    score_color = (

        GREEN if score >= 70

        else SECONDARY if score >= 40

        else RED

    )

    score_card = Table(

        [[

            Paragraph(
                "<b>MATCH SCORE</b>",
                ParagraphStyle(
                    "ScoreLabel",
                    fontName="Helvetica-Bold",
                    fontSize=9,
                    textColor=GRAY,
                    alignment=TA_CENTER
                )
            ),

            Paragraph(
                f"<b>{score:.2f}%</b>",
                ParagraphStyle(
                    "ScoreValue",
                    fontName="Helvetica-Bold",
                    fontSize=23,
                    textColor=score_color,
                    alignment=TA_CENTER
                )
            ),

            Paragraph(
                f"<b>{escape(safe_text(evaluation_level))}</b>",
                ParagraphStyle(
                    "ScoreLevel",
                    fontName="Helvetica-Bold",
                    fontSize=11,
                    textColor=PRIMARY,
                    alignment=TA_CENTER
                )
            )

        ]],

        colWidths=[
            5.85 * cm,
            5.85 * cm,
            5.85 * cm
        ]
    )

    score_card.setStyle(

        TableStyle([

            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),

            ("BOX", (0, 0), (-1, -1), 1, PRIMARY),

            ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),

            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

            ("TOPPADDING", (0, 0), (-1, -1), 9),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 9)

        ])
    )

    story.append(score_card)

    story.append(Spacer(1, 5))

    # ======================================
    # CANDIDATE INFORMATION
    # ======================================

    story.append(
        Paragraph(
            "CANDIDATE INFORMATION",
            styles["SectionHeading"]
        )
    )

    information = [

        ["Full Name", candidate_name],

        ["Email", candidate_email],

        ["Phone", candidate_phone],

        ["Job Title", candidate_job],

        ["Original CV", file_name],

        ["Evaluation Level", evaluation_level]

    ]

    table_data = []

    for label, value in information:

        table_data.append([

            Paragraph(
                f"<b>{escape(label)}</b>",
                styles["BodyCustom"]
            ),

            Paragraph(
                escape(safe_text(value)),
                styles["BodyCustom"]
            )

        ])

    info_table = Table(

        table_data,

        colWidths=[
            4.5 * cm,
            13.05 * cm
        ]
    )

    info_table.setStyle(

        TableStyle([

            ("BACKGROUND", (0, 0), (0, -1), LIGHT_BG),

            ("BACKGROUND", (1, 0), (1, -1), WHITE),

            ("GRID", (0, 0), (-1, -1), 0.4, BORDER),

            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),

            ("LEFTPADDING", (0, 0), (-1, -1), 7),

            ("RIGHTPADDING", (0, 0), (-1, -1), 7),

            ("TOPPADDING", (0, 0), (-1, -1), 4),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 4)

        ])
    )

    story.append(info_table)

    # ======================================
    # SKILLS MATCHING
    # ======================================

    matched_skills = normalize_list(
        candidate.get("matched_skills", [])
    )

    missing_skills = normalize_list(
        candidate.get("missing_skills", [])
    )

    story.append(Spacer(1, 7))

    story.append(
        Paragraph(
            "SKILLS MATCHING RESULTS",
            styles["SectionHeading"]
        )
    )

    story.append(
        HRFlowable(
            width="100%",
            thickness=0.8,
            color=BORDER,
            spaceAfter=5
        )
    )

    matched_content = [

        Paragraph(
            "<b>MATCHED SKILLS</b>",
            ParagraphStyle(
                "MatchedTitle",
                fontName="Helvetica-Bold",
                fontSize=9,
                textColor=GREEN
            )
        )

    ]

    if matched_skills:

        for skill in matched_skills:

            matched_content.append(
                Paragraph(
                    f"<font color='#15803D'>●</font> "
                    f"{escape(safe_text(skill))}",
                    styles["BodyCustom"]
                )
            )

    else:

        matched_content.append(
            Paragraph(
                "No matched skills found.",
                styles["BodyCustom"]
            )
        )

    missing_content = [

        Paragraph(
            "<b>MISSING SKILLS</b>",
            ParagraphStyle(
                "MissingTitle",
                fontName="Helvetica-Bold",
                fontSize=9,
                textColor=RED
            )
        )

    ]

    if missing_skills:

        for skill in missing_skills:

            missing_content.append(
                Paragraph(
                    f"<font color='#DC2626'>●</font> "
                    f"{escape(safe_text(skill))}",
                    styles["BodyCustom"]
                )
            )

    else:

        missing_content.append(
            Paragraph(
                "No missing skills.",
                styles["BodyCustom"]
            )
        )

    skills_table = Table(

        [[
            matched_content,
            missing_content
        ]],

        colWidths=[
            8.775 * cm,
            8.775 * cm
        ]
    )

    skills_table.setStyle(

        TableStyle([

            ("BACKGROUND", (0, 0), (0, 0), LIGHT_GREEN),

            ("BACKGROUND", (1, 0), (1, 0), LIGHT_RED),

            ("BOX", (0, 0), (0, 0), 0.8, GREEN),

            ("BOX", (1, 0), (1, 0), 0.8, RED),

            ("VALIGN", (0, 0), (-1, -1), "TOP"),

            ("LEFTPADDING", (0, 0), (-1, -1), 9),

            ("RIGHTPADDING", (0, 0), (-1, -1), 9),

            ("TOPPADDING", (0, 0), (-1, -1), 7),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)

        ])
    )

    story.append(skills_table)

    # ======================================
    # ADDITIONAL INFORMATION
    # ======================================

    sections = [

        ("Professional Summary", "professional_summary"),

        ("Technical Skills", "technical_skills"),

        ("Soft Skills", "soft_skills"),

        ("Education", "education"),

        ("Work Experience", "experience"),

        ("Projects", "projects"),

        ("Certifications", "certifications"),

        ("Languages", "languages")

    ]

    for section_title, key in sections:

        add_section(
            story,
            section_title,
            details.get(key),
            styles
        )

    # ======================================
    # IMPORTANT NOTE
    # ======================================

    note_content = [

        Paragraph(
            "<b>IMPORTANT NOTE</b>",
            ParagraphStyle(
                "NoteTitle",
                fontName="Helvetica-Bold",
                fontSize=8,
                textColor=PRIMARY
            )
        ),

        Spacer(1, 3),

        Paragraph(
            "Match scores are based on technical skill matching. "
            "They should support human review and should not be used "
            "as the sole basis for hiring decisions.",
            styles["SmallCustom"]
        )

    ]

    note_table = Table(

        [[note_content]],

        colWidths=[17.55 * cm]
    )

    note_table.setStyle(

        TableStyle([

            ("BACKGROUND", (0, 0), (-1, -1), LIGHT_BG),

            ("BOX", (0, 0), (-1, -1), 0.7, BORDER),

            ("LEFTPADDING", (0, 0), (-1, -1), 9),

            ("RIGHTPADDING", (0, 0), (-1, -1), 9),

            ("TOPPADDING", (0, 0), (-1, -1), 7),

            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)

        ])
    )

    story.append(Spacer(1, 7))

    story.append(note_table)

    story.append(Spacer(1, 7))

    story.append(

        Paragraph(
            "Generated by AI Recruitment System",
            ParagraphStyle(
                "FinalFooter",
                fontName="Helvetica",
                fontSize=8,
                alignment=TA_CENTER,
                textColor=GRAY
            )
        )
    )

    # ======================================
    # BUILD PDF
    # ======================================

    document.build(

        story,

        onFirstPage=add_page_footer,

        onLaterPages=add_page_footer
    )

    pdf_data = buffer.getvalue()

    buffer.close()

    return pdf_data