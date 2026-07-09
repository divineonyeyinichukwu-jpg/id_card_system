"""
pdf_engine.py
Layout Generation Engine — Chapter 3, Section 3.10.3.

Overlays each approved student's bio-data and passport photograph onto
a standard CR80 ID card layout, then compiles all cards into a single
print-ready batch PDF sheet (multiple cards per A4 page for cutting).
"""

import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor, white

CARD_WIDTH = 85.6 * mm   # CR80 standard ID card size
CARD_HEIGHT = 54 * mm
MARGIN = 10 * mm
GAP = 8 * mm

SDU_BLUE = HexColor("#0B3D91")
SDU_GOLD = HexColor("#D4AF37")


def _draw_card(c, x, y, application, base_dir):
    """Draw a single ID card at position (x, y) — bottom-left origin."""
    # Card border
    c.setFillColor(white)
    c.roundRect(x, y, CARD_WIDTH, CARD_HEIGHT, 4, fill=1, stroke=0)

    # Header band
    c.setFillColor(SDU_BLUE)
    c.roundRect(x, y + CARD_HEIGHT - 12 * mm, CARD_WIDTH, 12 * mm, 4, fill=1, stroke=0)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 8)
    c.drawCentredString(x + CARD_WIDTH / 2, y + CARD_HEIGHT - 5 * mm, "SOUTHERN DELTA UNIVERSITY")
    c.setFont("Helvetica", 6)
    c.drawCentredString(x + CARD_WIDTH / 2, y + CARD_HEIGHT - 9 * mm, "STUDENT IDENTITY CARD")

    # Passport photo
    photo_abs_path = os.path.join(base_dir, "static", application["photo_path"])
    photo_x = x + 4 * mm
    photo_y = y + 6 * mm
    photo_w = 20 * mm
    photo_h = 24 * mm
    try:
        c.drawImage(photo_abs_path, photo_x, photo_y, width=photo_w, height=photo_h,
                    preserveAspectRatio=True, anchor='c', mask='auto')
    except Exception:
        c.setStrokeColor(SDU_BLUE)
        c.rect(photo_x, photo_y, photo_w, photo_h, stroke=1, fill=0)

    # Bio-data
    text_x = photo_x + photo_w + 4 * mm
    text_y = y + CARD_HEIGHT - 16 * mm
    c.setFillColor(HexColor("#111111"))
    c.setFont("Helvetica-Bold", 7)
    c.drawString(text_x, text_y, application["full_name"][:28])

    c.setFont("Helvetica", 6)
    c.drawString(text_x, text_y - 5 * mm, f"Matric No: {application['matric_no']}")
    c.drawString(text_x, text_y - 9 * mm, f"Dept: {application['department'][:22]}")
    c.drawString(text_x, text_y - 13 * mm, f"Faculty: {application['faculty'][:20]}")

    # Gold footer accent
    c.setFillColor(SDU_GOLD)
    c.rect(x, y, CARD_WIDTH, 1.5 * mm, fill=1, stroke=0)


def generate_batch_pdf(applications, output_path, base_dir):
    """Lay out approved applications on A4 sheets, several cards per page,
    and save as a single consolidated PDF for the PVC card printer."""
    c = canvas.Canvas(output_path, pagesize=A4)
    page_w, page_h = A4

    cols = int((page_w - 2 * MARGIN) // (CARD_WIDTH + GAP))
    cols = max(cols, 1)
    rows = int((page_h - 2 * MARGIN) // (CARD_HEIGHT + GAP))
    rows = max(rows, 1)
    per_page = cols * rows

    for i, application in enumerate(applications):
        pos_in_page = i % per_page
        if i > 0 and pos_in_page == 0:
            c.showPage()

        col = pos_in_page % cols
        row = pos_in_page // cols

        x = MARGIN + col * (CARD_WIDTH + GAP)
        y = page_h - MARGIN - CARD_HEIGHT - row * (CARD_HEIGHT + GAP)

        _draw_card(c, x, y, application, base_dir)

    c.save()
    return output_path
