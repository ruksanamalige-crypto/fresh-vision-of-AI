"""PDF (ReportLab) and Excel-compatible CSV (Pandas) report generators."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from reportlab.graphics.shapes import Circle, Drawing, Polygon, Rect
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from config import Config

FOREST_GREEN = colors.HexColor("#1B4332")
LIME_GREEN = colors.HexColor("#40916C")
MINT_BG = colors.HexColor("#F1F8F5")
ROTTEN_RED = colors.HexColor("#C62828")
WARN_AMBER = colors.HexColor("#B26A00")
SLATE_BORDER = colors.HexColor("#D0D7DE")
TEXT_DARK = colors.HexColor("#1F2937")
TEXT_MUTED = colors.HexColor("#52606D")


def _build_brand_logo(size: float = 34.0) -> Drawing:
    """Create a crisp vector FreshVision AI leaf-badge logo for PDF headers."""
    drawing = Drawing(size, size)
    drawing.add(
        Rect(
            0,
            0,
            size,
            size,
            rx=8,
            ry=8,
            fillColor=colors.HexColor("#52B788"),
            strokeColor=colors.HexColor("#95D5B2"),
            strokeWidth=1.0,
        )
    )
    drawing.add(
        Circle(
            size * 0.50,
            size * 0.50,
            size * 0.30,
            fillColor=colors.HexColor("#1B4332"),
            strokeColor=colors.HexColor("#D8F3DC"),
            strokeWidth=1.0,
        )
    )
    drawing.add(
        Polygon(
            [
                size * 0.33,
                size * 0.34,
                size * 0.54,
                size * 0.68,
                size * 0.70,
                size * 0.52,
                size * 0.50,
                size * 0.30,
            ],
            fillColor=colors.HexColor("#80ED99"),
            strokeColor=colors.white,
            strokeWidth=0.6,
        )
    )
    return drawing


def _build_image_cell(image_path: str | Path, width: float = 2.0 * inch, height: float = 2.0 * inch) -> Any:
    """Create a ReportLab Image flowable if the file exists, else a fallback text label."""
    path = Path(image_path)
    if path.exists():
        return RLImage(str(path), width=width, height=height)
    styles = getSampleStyleSheet()
    return Paragraph("<i>Image unavailable</i>", styles["Normal"])


def generate_pdf_report(
    record: dict[str, Any],
    output_path: Path | str | None = None,
) -> Path:
    """Generate a formatted FreshVision AI PDF inspection report using ReportLab."""
    inspection_id = record["inspection_id"]
    pdf_path = Path(output_path) if output_path else (Config.PDF_REPORT_DIR / f"{inspection_id}_report.pdf")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        rightMargin=36,
        leftMargin=36,
        topMargin=32,
        bottomMargin=32,
        title=f"FreshVision AI Inspection Report - {inspection_id}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "FVTitle",
        parent=styles["Heading1"],
        fontSize=20,
        leading=24,
        textColor=colors.white,
        fontName="Helvetica-Bold",
    )
    subtitle_style = ParagraphStyle(
        "FVSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13,
        textColor=colors.HexColor("#D8F3DC"),
    )
    section_style = ParagraphStyle(
        "FVSection",
        parent=styles["Heading2"],
        fontSize=12.5,
        leading=16,
        textColor=FOREST_GREEN,
        fontName="Helvetica-Bold",
        spaceBefore=8,
        spaceAfter=6,
    )
    body_style = ParagraphStyle(
        "FVBody",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=14,
        textColor=TEXT_DARK,
    )
    caption_style = ParagraphStyle(
        "FVCaption",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=TEXT_MUTED,
        alignment=1,
    )

    story: list[Any] = []

    # Branded Header Banner with Vector Logo
    brand_cell = Table(
        [[_build_brand_logo(34), Paragraph("FreshVision AI", title_style)]],
        colWidths=[0.58 * inch, 4.12 * inch],
    )
    brand_cell.setStyle(
        TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ])
    )
    banner_data = [[
        brand_cell,
        Paragraph("QUALITY INSPECTION REPORT", ParagraphStyle(
            "FVBadge", parent=styles["Normal"], fontSize=9.5, textColor=colors.white,
            alignment=2, fontName="Helvetica-Bold"
        )),
    ], [
        Paragraph("Intelligent Food Freshness Detection & Explainable AI Diagnostics", subtitle_style),
        Paragraph(f"ID: {inspection_id}", ParagraphStyle(
            "FVId", parent=styles["Normal"], fontSize=9, textColor=colors.HexColor("#D8F3DC"), alignment=2
        )),
    ]]
    banner_table = Table(banner_data, colWidths=[4.7 * inch, 2.5 * inch])
    banner_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), FOREST_GREEN),
            ("TOPPADDING", (0, 0), (-1, 0), 12),
            ("BOTTOMPADDING", (0, 1), (-1, 1), 12),
            ("LEFTPADDING", (0, 0), (0, -1), 14),
            ("RIGHTPADDING", (1, 0), (1, -1), 14),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ])
    )
    story.append(banner_table)
    story.append(Spacer(1, 14))

    # Inspection Metadata & Classification Results
    story.append(Paragraph("1. Inspection Summary", section_style))

    freshness = record.get("freshness", "Unknown")
    quality_status = record.get("quality_status", "REVIEW")
    confidence = float(record.get("confidence", 0.0))

    if quality_status == "GOOD":
        status_color = LIME_GREEN
    elif quality_status == "POOR":
        status_color = ROTTEN_RED
    else:
        status_color = WARN_AMBER

    summary_rows = [
        ["Inspection ID", inspection_id, "Date & Time", record.get("created_at", record.get("timestamp", ""))],
        ["Uploaded Filename", record.get("original_filename", "N/A"), "Produce Type", record.get("produce_type", "N/A")],
        ["Predicted Class", record.get("predicted_class", "N/A"), "Freshness Condition", freshness],
        ["Confidence Score", f"{confidence:.2f}%", "Quality Status", quality_status],
    ]
    summary_table = Table(summary_rows, colWidths=[1.35 * inch, 2.25 * inch, 1.35 * inch, 2.25 * inch])
    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), MINT_BG),
            ("BACKGROUND", (2, 0), (2, -1), MINT_BG),
            ("TEXTCOLOR", (0, 0), (-1, -1), TEXT_DARK),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
            ("FONTNAME", (3, 3), (3, 3), "Helvetica-Bold"),
            ("TEXTCOLOR", (3, 3), (3, 3), status_color),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.6, SLATE_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ])
    )
    story.append(summary_table)
    story.append(Spacer(1, 14))

    # Visual Inspection & Grad-CAM Comparison
    story.append(Paragraph("2. Visual Evidence & Grad-CAM Explainability", section_style))

    orig_img_path = record.get("original_preview_path") or record.get("stored_image_path", "")
    heatmap_img_path = record.get("heatmap_path", "")
    overlay_img_path = record.get("overlay_path", "")

    visual_table = Table(
        [
            [
                _build_image_cell(orig_img_path, width=2.1 * inch, height=2.1 * inch),
                _build_image_cell(heatmap_img_path, width=2.1 * inch, height=2.1 * inch),
                _build_image_cell(overlay_img_path, width=2.1 * inch, height=2.1 * inch),
            ],
            [
                Paragraph("<b>Original Uploaded Image</b><br/>Resized RGB Input (224x224)", caption_style),
                Paragraph("<b>Grad-CAM Heatmap</b><br/>Class Activation Intensity", caption_style),
                Paragraph("<b>Grad-CAM Overlay</b><br/>Influential Surface Regions", caption_style),
            ],
        ],
        colWidths=[2.4 * inch, 2.4 * inch, 2.4 * inch],
    )
    visual_table.setStyle(
        TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 0.6, SLATE_BORDER),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, SLATE_BORDER),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("BACKGROUND", (0, 1), (-1, 1), MINT_BG),
        ])
    )
    story.append(visual_table)
    story.append(Spacer(1, 14))

    # Assessment Notes
    story.append(Paragraph("3. Assessment Notes & Methodology", section_style))
    summary_text = (
        f"The uploaded produce sample (<b>{record.get('original_filename', 'image')}</b>) was analyzed "
        f"using FreshVision AI's EfficientNet-B0 deep learning classifier. The model predicted "
        f"<b>{record.get('predicted_class', 'N/A')}</b> (Produce Type: <b>{record.get('produce_type', 'N/A')}</b>, "
        f"Condition: <b>{freshness}</b>) with a softmax confidence score of <b>{confidence:.2f}%</b>, "
        f"resulting in quality status <b>{quality_status}</b>."
    )
    story.append(Paragraph(summary_text, body_style))
    story.append(Spacer(1, 6))

    if record.get("gradcam_explanation"):
        story.append(
            Paragraph(
                f"<b>Grad-CAM Region Attribution:</b> {record['gradcam_explanation']}",
                body_style,
            )
        )
        story.append(Spacer(1, 6))

    if record.get("uncertainty_warning"):
        warn_style = ParagraphStyle(
            "FVWarn", parent=body_style, textColor=WARN_AMBER, backColor=colors.HexColor("#FFF8E1")
        )
        story.append(Paragraph(f"<b>Uncertainty Advisory:</b> {record['uncertainty_warning']}", warn_style))
        story.append(Spacer(1, 6))

    disclaimer = (
        "<i>Explainability & Calibration Note:</i> Grad-CAM highlights image regions that most strongly "
        "influenced the convolutional neural network's predicted class; it is a model interpretation aid "
        "rather than microbiological proof of spoilage. Confidence percentages represent uncalibrated "
        "softmax scores across the 20 trained categories and should complement standard human inspection."
    )
    story.append(Paragraph(disclaimer, ParagraphStyle("FVNote", parent=body_style, fontSize=8.5, textColor=TEXT_MUTED)))

    story.append(Spacer(1, 14))
    story.append(HRFlowable(width="100%", thickness=0.6, color=SLATE_BORDER))
    story.append(Spacer(1, 6))
    footer_text = (
        f"Generated by FreshVision AI v{Config.APP_VERSION} on "
        f"{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    story.append(Paragraph(footer_text, caption_style))

    doc.build(story)
    return pdf_path


def generate_csv_report(
    records: list[dict[str, Any]],
    output_path: Path | str | None = None,
) -> Path:
    """Generate an Excel-compatible CSV file of inspection records using Pandas."""
    csv_path = (
        Path(output_path)
        if output_path
        else (Config.CSV_REPORT_DIR / f"freshvision_inspections_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv")
    )
    csv_path.parent.mkdir(parents=True, exist_ok=True)

    rows = [
        {
            "Inspection ID": r.get("inspection_id", ""),
            "Date and Time": r.get("created_at", r.get("timestamp", "")),
            "Image Filename": r.get("original_filename", ""),
            "Produce Type": r.get("produce_type", ""),
            "Freshness Condition": r.get("freshness", ""),
            "Confidence Score (%)": round(float(r.get("confidence", 0.0)), 2),
            "Quality Status": r.get("quality_status", ""),
        }
        for r in records
    ]

    columns = [
        "Inspection ID",
        "Date and Time",
        "Image Filename",
        "Produce Type",
        "Freshness Condition",
        "Confidence Score (%)",
        "Quality Status",
    ]
    df = pd.DataFrame(rows, columns=columns)
    df.to_csv(csv_path, index=False, encoding="utf-8-sig")
    return csv_path
