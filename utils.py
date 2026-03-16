"""
utils.py — VisitLog Utility Functions
Visitor Management System for BHEL (Bharat Heavy Electricals Limited)
"""

import io
import random
import string
import base64
from datetime import datetime, timezone, timedelta
from PIL import Image
import qrcode
from reportlab.lib.pagesizes import A6
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image as RLImage
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.pdfgen import canvas

# ─────────────────────────────────────────────
# CONSTANTS
# ─────────────────────────────────────────────

DEPARTMENTS = [
    "Administration",
    "Civil Engineering",
    "Corporate Communications",
    "Design & Engineering",
    "Electrical Engineering",
    "Electronics Division",
    "Finance & Accounts",
    "Human Resources",
    "Information Technology",
    "Instrumentation",
    "Legal",
    "Manufacturing",
    "Materials Management",
    "Mechanical Engineering",
    "Project Management",
    "Quality Assurance",
    "Research & Development",
    "Security",
]

GATES = [
    "Gate 1 — Main Entrance",
    "Gate 2 — North Entry",
    "Gate 3 — South Entry",
    "Gate 4 — Workshop Gate",
    "Gate 5 — Vendor Gate",
    "Gate 6 — Emergency Exit",
]

PURPOSES = [
    "Official Meeting",
    "Vendor / Supplier Visit",
    "Interview / Recruitment",
    "Maintenance & Repair",
    "Delivery / Dispatch",
    "Audit / Inspection",
    "Training / Workshop",
    "Personal Visit",
    "Other",
]

VISITOR_TYPES = [
    "Individual",
    "Vendor",
    "Contractor",
    "Government Official",
    "Media",
    "Student / Intern",
    "VIP / Dignitary",
]

VEHICLE_TYPES = [
    "None",
    "Two Wheeler",
    "Four Wheeler",
    "Heavy Vehicle",
    "Bicycle",
]

IST = timezone(timedelta(hours=5, minutes=30))

# ─────────────────────────────────────────────
# DATETIME HELPERS
# ─────────────────────────────────────────────

def now_ist() -> datetime:
    """Return current IST datetime."""
    return datetime.now(IST)


def now_str() -> str:
    """Return formatted IST datetime string."""
    return now_ist().strftime("%d %b %Y, %I:%M %p IST")


def today_str() -> str:
    """Return formatted IST date string."""
    return now_ist().strftime("%Y-%m-%d")


def today_display() -> str:
    return now_ist().strftime("%d %B %Y")


def get_current_shift() -> str:
    """
    Determine the current shift based on IST hour.
    Morning  : 06:00 – 13:59
    Evening  : 14:00 – 21:59
    Night    : 22:00 – 05:59
    """
    hour = now_ist().hour
    if 6 <= hour < 14:
        return "Morning"
    elif 14 <= hour < 22:
        return "Evening"
    else:
        return "Night"


def format_duration(checkin_time, checkout_time=None) -> str:
    """
    Format duration between two datetime strings or from checkin to now.
    Returns string like '2h 34m' or '45m'.
    """
    if isinstance(checkin_time, str):
        try:
            checkin_dt = datetime.fromisoformat(checkin_time)
        except ValueError:
            return "—"
    else:
        checkin_dt = checkin_time

    if checkin_dt.tzinfo is None:
        checkin_dt = checkin_dt.replace(tzinfo=IST)

    if checkout_time:
        if isinstance(checkout_time, str):
            try:
                checkout_dt = datetime.fromisoformat(checkout_time)
            except ValueError:
                return "—"
        else:
            checkout_dt = checkout_time
        if checkout_dt.tzinfo is None:
            checkout_dt = checkout_dt.replace(tzinfo=IST)
    else:
        checkout_dt = now_ist()

    delta = checkout_dt - checkin_dt
    total_minutes = int(delta.total_seconds() / 60)

    if total_minutes < 0:
        return "—"

    hours = total_minutes // 60
    minutes = total_minutes % 60

    if hours > 0:
        return f"{hours}h {minutes}m"
    else:
        return f"{minutes}m"


def is_overstay(checkin_time, threshold_hours: int = 4) -> bool:
    """Return True if visitor has been inside longer than threshold_hours."""
    if isinstance(checkin_time, str):
        try:
            checkin_dt = datetime.fromisoformat(checkin_time)
        except ValueError:
            return False
    else:
        checkin_dt = checkin_time

    if checkin_dt.tzinfo is None:
        checkin_dt = checkin_dt.replace(tzinfo=IST)

    elapsed = now_ist() - checkin_dt
    return elapsed.total_seconds() > (threshold_hours * 3600)


# ─────────────────────────────────────────────
# VALIDATION
# ─────────────────────────────────────────────

def is_valid_indian_mobile(number: str) -> bool:
    """
    Validate Indian mobile number:
    - Exactly 10 digits
    - Starts with 6, 7, 8, or 9
    """
    number = number.strip().replace(" ", "").replace("-", "")
    if len(number) == 10 and number.isdigit() and number[0] in "6789":
        return True
    return False


# ─────────────────────────────────────────────
# GATE PASS GENERATOR
# ─────────────────────────────────────────────

def generate_gate_pass() -> str:
    """Generate a unique gate pass in BHEL-XXXXXX format (alphanumeric)."""
    suffix = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"BHEL-{suffix}"


# ─────────────────────────────────────────────
# QR CODE
# ─────────────────────────────────────────────

def generate_qr_code(data: str) -> bytes:
    """
    Generate a QR code PNG image for the given data.
    Returns raw PNG bytes.
    """
    qr = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=8,
        border=2,
    )
    qr.add_data(data)
    qr.make(fit=True)

    img = qr.make_image(fill_color="#003087", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf.getvalue()


# ─────────────────────────────────────────────
# IMAGE HELPERS
# ─────────────────────────────────────────────

def compress_image(image_bytes: bytes) -> str:
    """
    Compress and resize image to max 400x400, quality 72.
    Returns base64-encoded JPEG string.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        img = img.convert("RGB")
        img.thumbnail((400, 400), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=72, optimize=True)
        buf.seek(0)
        encoded = base64.b64encode(buf.getvalue()).decode("utf-8")
        return encoded
    except Exception:
        return ""


def decode_image(encoded: str):
    """
    Decode a base64 JPEG string to a PIL Image.
    Returns PIL Image or None.
    """
    if not encoded:
        return None
    try:
        img_bytes = base64.b64decode(encoded)
        return Image.open(io.BytesIO(img_bytes))
    except Exception:
        return None


def image_to_bytes(encoded: str) -> bytes:
    """Decode base64 string to raw bytes."""
    if not encoded:
        return b""
    try:
        return base64.b64decode(encoded)
    except Exception:
        return b""


# ─────────────────────────────────────────────
# PDF VISITOR BADGE (ReportLab A6)
# ─────────────────────────────────────────────

BHEL_NAVY = colors.HexColor("#003087")
BHEL_ORANGE = colors.HexColor("#E8601C")
BHEL_GOLD = colors.HexColor("#FFD700")
BHEL_LIGHT = colors.HexColor("#F0F2F6")
BADGE_WHITE = colors.white

def generate_visitor_badge(visitor: dict) -> bytes:
    """
    Generate a PDF visitor badge (A6 size) using ReportLab.
    visitor dict keys: name, gate_pass, checkin_time, host_name, department,
                       visit_purpose, gate, photo (base64), contact
    Returns raw PDF bytes.
    """
    buf = io.BytesIO()
    w, h = A6  # 105mm x 148mm

    c = canvas.Canvas(buf, pagesize=A6)

    # ── Navy header band ──
    c.setFillColor(BHEL_NAVY)
    c.rect(0, h - 38 * mm, w, 38 * mm, fill=1, stroke=0)

    # BHEL circle logo placeholder
    c.setFillColor(BHEL_ORANGE)
    c.circle(16 * mm, h - 14 * mm, 9 * mm, fill=1, stroke=0)
    c.setFillColor(BADGE_WHITE)
    c.setFont("Helvetica-Bold", 7)
    c.drawCentredString(16 * mm, h - 15.5 * mm, "BHEL")

    # BHEL title
    c.setFillColor(BADGE_WHITE)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(28 * mm, h - 11 * mm, "Bharat Heavy Electricals Limited")
    c.setFont("Helvetica", 7)
    c.drawString(28 * mm, h - 17 * mm, "भारत हेवी इलेक्ट्रिकल्स लिमिटेड")

    c.setFillColor(BHEL_GOLD)
    c.setFont("Helvetica-Oblique", 7)
    c.drawString(28 * mm, h - 23 * mm, "A Government of India Enterprise")

    # ── Tricolor accent ──
    bar_y = h - 40 * mm
    third = w / 3
    c.setFillColor(colors.HexColor("#FF9933"))
    c.rect(0, bar_y, third, 2.5 * mm, fill=1, stroke=0)
    c.setFillColor(BADGE_WHITE)
    c.rect(third, bar_y, third, 2.5 * mm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#138808"))
    c.rect(2 * third, bar_y, third, 2.5 * mm, fill=1, stroke=0)

    # ── VISITOR PASS banner ──
    c.setFillColor(BHEL_ORANGE)
    c.rect(0, h - 47 * mm, w, 7 * mm, fill=1, stroke=0)
    c.setFillColor(BADGE_WHITE)
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(w / 2, h - 44.5 * mm, "V I S I T O R   P A S S")

    # ── Photo ──
    photo_x = 5 * mm
    photo_y = h - 85 * mm
    photo_w = 28 * mm
    photo_h = 33 * mm

    if visitor.get("photo"):
        try:
            img_data = image_to_bytes(visitor["photo"])
            pil_img = Image.open(io.BytesIO(img_data)).convert("RGB")
            pil_img.thumbnail((200, 250), Image.LANCZOS)
            img_buf = io.BytesIO()
            pil_img.save(img_buf, format="JPEG")
            img_buf.seek(0)
            rl_img = RLImage(img_buf, width=photo_w, height=photo_h)
            rl_img.drawOn(c, photo_x, photo_y)
        except Exception:
            c.setFillColor(colors.HexColor("#CCCCCC"))
            c.rect(photo_x, photo_y, photo_w, photo_h, fill=1, stroke=0)
            c.setFillColor(colors.HexColor("#888888"))
            c.setFont("Helvetica", 6)
            c.drawCentredString(photo_x + photo_w / 2, photo_y + photo_h / 2, "No Photo")
    else:
        c.setFillColor(colors.HexColor("#CCCCCC"))
        c.rect(photo_x, photo_y, photo_w, photo_h, fill=1, stroke=0)
        c.setFillColor(colors.HexColor("#888888"))
        c.setFont("Helvetica", 6)
        c.drawCentredString(photo_x + photo_w / 2, photo_y + photo_h / 2, "No Photo")

    # Photo border
    c.setStrokeColor(BHEL_NAVY)
    c.setLineWidth(0.5)
    c.rect(photo_x, photo_y, photo_w, photo_h, fill=0, stroke=1)

    # ── Details table ──
    details_x = 36 * mm
    details_y = h - 50 * mm
    line_h = 6.5 * mm
    label_w = 22 * mm

    fields = [
        ("Name", visitor.get("name", "—")),
        ("Gate Pass", visitor.get("gate_pass", "—")),
        ("Date", _fmt_date(visitor.get("checkin_time", ""))),
        ("Host", visitor.get("host_name", "—")),
        ("Department", _short(visitor.get("department", "—"), 20)),
        ("Purpose", _short(visitor.get("visit_purpose", "—"), 20)),
        ("Gate", _short(visitor.get("gate", "—"), 20)),
    ]

    for i, (label, value) in enumerate(fields):
        y_pos = details_y - i * line_h
        # Label
        c.setFillColor(BHEL_NAVY)
        c.setFont("Helvetica-Bold", 6.5)
        c.drawString(details_x, y_pos, label + ":")
        # Value
        c.setFillColor(colors.black)
        c.setFont("Helvetica", 6.5)
        if label == "Gate Pass":
            c.setFont("Helvetica-Bold", 7)
            c.setFillColor(BHEL_ORANGE)
        c.drawString(details_x + label_w, y_pos, str(value))

    # ── Gate Pass highlight box ──
    gp_y = h - 91 * mm
    c.setFillColor(BHEL_NAVY)
    c.roundRect(5 * mm, gp_y, w - 10 * mm, 10 * mm, 2 * mm, fill=1, stroke=0)
    c.setFillColor(BHEL_GOLD)
    c.setFont("Helvetica-Bold", 11)
    c.drawCentredString(w / 2, gp_y + 3.5 * mm, visitor.get("gate_pass", "BHEL-XXXXXX"))

    # ── QR Code ──
    qr_data = f"BHEL-VISITLOG|{visitor.get('gate_pass','')}/{visitor.get('name','')}/{visitor.get('contact','')}"
    qr_bytes = generate_qr_code(qr_data)
    qr_img = Image.open(io.BytesIO(qr_bytes))
    qr_buf = io.BytesIO()
    qr_img.save(qr_buf, format="PNG")
    qr_buf.seek(0)
    qr_rl = RLImage(qr_buf, width=22 * mm, height=22 * mm)
    qr_rl.drawOn(c, 5 * mm, h - 116 * mm)

    # Valid text
    c.setFillColor(colors.HexColor("#CC0000"))
    c.setFont("Helvetica-Bold", 7)
    c.drawString(30 * mm, h - 106 * mm, "VALID FOR TODAY ONLY")

    c.setFillColor(colors.black)
    c.setFont("Helvetica", 6)
    c.drawString(30 * mm, h - 111 * mm, f"Contact: {visitor.get('contact','—')}")
    c.drawString(30 * mm, h - 115 * mm, f"Visiting: {_short(visitor.get('host_name','—'),22)}, {_short(visitor.get('department','—'),18)}")

    # ── Navy footer ──
    c.setFillColor(BHEL_NAVY)
    c.rect(0, 0, w, 12 * mm, fill=1, stroke=0)
    c.setFillColor(BADGE_WHITE)
    c.setFont("Helvetica-Bold", 6)
    c.drawCentredString(w / 2, 8 * mm, "Bharat Heavy Electricals Limited — Security Department")
    c.setFont("Helvetica", 5.5)
    c.drawCentredString(w / 2, 4.5 * mm, "This pass must be worn visibly at all times on BHEL premises")
    c.setFillColor(BHEL_GOLD)
    c.setFont("Helvetica-Bold", 5.5)
    c.drawCentredString(w / 2, 1.5 * mm, "Security Helpline: 1800-XXX-XXXX  |  visitlog@bhel.in")

    c.save()
    buf.seek(0)
    return buf.getvalue()


def _fmt_date(dt_str: str) -> str:
    """Format ISO datetime string to DD Mon YYYY."""
    if not dt_str:
        return today_display()
    try:
        dt = datetime.fromisoformat(str(dt_str))
        return dt.strftime("%d %b %Y")
    except Exception:
        return today_display()


def _short(text: str, max_len: int) -> str:
    """Truncate text to max_len with ellipsis."""
    if not text:
        return "—"
    text = str(text)
    if len(text) <= max_len:
        return text
    return text[:max_len - 1] + "…"
