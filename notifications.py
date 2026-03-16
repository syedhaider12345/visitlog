"""
notifications.py — VisitLog Notification Layer
Gmail SMTP email + Fast2SMS integration
Visitor Management System for BHEL
"""

import smtplib
import ssl
import requests
import streamlit as st
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Tuple


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def _get_secret(key: str, default=None):
    """Safely read a Streamlit secret."""
    try:
        return st.secrets[key]
    except Exception:
        return default


def _email_enabled() -> bool:
    return str(_get_secret("EMAIL_ENABLED", "false")).lower() == "true"


def _sms_enabled() -> bool:
    return str(_get_secret("SMS_ENABLED", "false")).lower() == "true"


def _bhel_unit() -> str:
    return _get_secret("BHEL_UNIT", "BHEL")


def _security_helpline() -> str:
    return _get_secret("SECURITY_HELPLINE", "1800-XXX-XXXX")


# ─────────────────────────────────────────────
# HTML EMAIL TEMPLATES
# ─────────────────────────────────────────────

def _base_html(title: str, header_color: str, body_html: str) -> str:
    """Wrap content in a styled BHEL email shell."""
    unit = _bhel_unit()
    helpline = _security_helpline()
    return f"""
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{title}</title>
</head>
<body style="margin:0;padding:0;background:#f4f6fb;font-family:Arial,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="background:#f4f6fb;padding:24px 0;">
    <tr><td align="center">
      <table width="600" cellpadding="0" cellspacing="0"
             style="background:#ffffff;border-radius:10px;overflow:hidden;
                    box-shadow:0 4px 24px rgba(0,48,135,0.12);">

        <!-- HEADER -->
        <tr>
          <td style="background:{header_color};padding:24px 32px;">
            <table width="100%" cellpadding="0" cellspacing="0">
              <tr>
                <td>
                  <div style="display:inline-block;background:#E8601C;border-radius:50%;
                               width:44px;height:44px;text-align:center;line-height:44px;
                               color:#fff;font-weight:bold;font-size:13px;vertical-align:middle;">
                    BHEL
                  </div>
                  &nbsp;
                  <span style="color:#ffffff;font-size:18px;font-weight:bold;vertical-align:middle;">
                    Bharat Heavy Electricals Limited
                  </span>
                  <br>
                  <span style="color:#FFD700;font-size:11px;margin-left:52px;">
                    A Government of India Enterprise &nbsp;|&nbsp; {unit}
                  </span>
                </td>
                <td align="right" style="color:#ffffff;font-size:12px;">
                  <strong>VisitLog</strong><br>
                  <span style="color:#FFD700;">Visitor Management System</span>
                </td>
              </tr>
            </table>
          </td>
        </tr>

        <!-- TRICOLOR -->
        <tr>
          <td height="4" style="background:linear-gradient(to right,#FF9933 33%,#ffffff 33% 66%,#138808 66%);">&nbsp;</td>
        </tr>

        <!-- BODY -->
        <tr>
          <td style="padding:28px 32px;">
            {body_html}
          </td>
        </tr>

        <!-- FOOTER -->
        <tr>
          <td style="background:#003087;padding:16px 32px;text-align:center;">
            <p style="color:#FFD700;font-size:11px;margin:0 0 4px;">
              Security Helpline: {helpline}
            </p>
            <p style="color:#b0c0e0;font-size:10px;margin:0;">
              This is an automated message from VisitLog — BHEL Visitor Management System.<br>
              Please do not reply to this email.
            </p>
          </td>
        </tr>

      </table>
    </td></tr>
  </table>
</body>
</html>
"""


def _visitor_table(v: dict) -> str:
    """Generate HTML table of visitor details."""
    rows = [
        ("Visitor Name", v.get("name", "—")),
        ("Gate Pass", f'<span style="font-family:monospace;font-size:16px;font-weight:bold;color:#E8601C;">{v.get("gate_pass","—")}</span>'),
        ("Mobile", v.get("contact", "—")),
        ("Host Name", v.get("host_name", "—")),
        ("Host Email", v.get("host_email", "—")),
        ("Department", v.get("department", "—")),
        ("Purpose", v.get("visit_purpose", "—")),
        ("Entry Gate", v.get("gate", "—")),
        ("Shift", v.get("shift", "—")),
        ("Visitor Type", v.get("visitor_type", "—")),
        ("Check-In", str(v.get("checkin_time", "—"))),
    ]
    html = '<table width="100%" cellpadding="8" cellspacing="0" style="border-collapse:collapse;">'
    for i, (label, value) in enumerate(rows):
        bg = "#f8f9fc" if i % 2 == 0 else "#ffffff"
        html += f"""
        <tr style="background:{bg};border-bottom:1px solid #e8eaf0;">
          <td style="color:#003087;font-weight:bold;font-size:13px;width:40%;">{label}</td>
          <td style="color:#333;font-size:13px;">{value}</td>
        </tr>"""
    html += "</table>"
    return html


# ─────────────────────────────────────────────
# HOST EMAIL
# ─────────────────────────────────────────────

def send_host_email(host_email: str, visitor_data: dict) -> Tuple[bool, str]:
    """
    Send a visitor arrival notification email to the host.
    Returns (success: bool, message: str).
    """
    if not _email_enabled():
        return True, "Email notifications disabled"

    sender = _get_secret("EMAIL_SENDER", "")
    password = _get_secret("EMAIL_PASSWORD", "")

    if not sender or not password:
        return False, "Email credentials not configured"

    gate_pass = visitor_data.get("gate_pass", "—")
    visitor_name = visitor_data.get("name", "Visitor")

    body_html = f"""
    <h2 style="color:#003087;margin-top:0;">Visitor Has Arrived</h2>
    <p style="color:#444;font-size:14px;">
      Dear <strong>{visitor_data.get('host_name','Host')}</strong>,<br><br>
      A visitor has arrived to meet you at BHEL premises.
      Please find the details below:
    </p>

    {_visitor_table(visitor_data)}

    <!-- Gate Pass Highlight -->
    <div style="background:#003087;border-radius:8px;padding:16px 24px;margin:20px 0;text-align:center;">
      <p style="color:#b0c0e0;font-size:12px;margin:0 0 6px;">GATE PASS NUMBER</p>
      <p style="color:#FFD700;font-family:monospace;font-size:24px;font-weight:bold;
                letter-spacing:3px;margin:0;">{gate_pass}</p>
    </div>

    <p style="color:#666;font-size:13px;margin-top:20px;">
      ⚠️ Please collect your visitor from the reception area.<br>
      The visitor's access is valid for <strong>today only</strong>.<br>
      If you were not expecting this visitor, please contact Security immediately.
    </p>
    """

    html_content = _base_html(
        title=f"Visitor Arrived — {visitor_name}",
        header_color="#003087",
        body_html=body_html,
    )

    subject = f"[VisitLog] Visitor Arrived — {visitor_name} | {gate_pass}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"VisitLog — BHEL <{sender}>"
    msg["To"] = host_email
    msg.attach(MIMEText(html_content, "html"))

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender, password)
            server.sendmail(sender, host_email, msg.as_string())
        return True, "Email sent successfully"
    except smtplib.SMTPAuthenticationError:
        return False, "Gmail authentication failed — check App Password"
    except smtplib.SMTPException as e:
        return False, f"SMTP error: {e}"
    except Exception as e:
        return False, f"Email error: {e}"


# ─────────────────────────────────────────────
# VISITOR SMS
# ─────────────────────────────────────────────

def send_visitor_sms(contact: str, visitor_data: dict) -> Tuple[bool, str]:
    """
    Send check-in confirmation SMS to visitor via Fast2SMS.
    Returns (success: bool, message: str).
    """
    if not _sms_enabled():
        return True, "SMS notifications disabled"

    api_key = _get_secret("FAST2SMS_KEY", "")
    if not api_key:
        return False, "Fast2SMS API key not configured"

    gate_pass = visitor_data.get("gate_pass", "—")
    host_name = visitor_data.get("host_name", "—")
    gate = visitor_data.get("gate", "—")
    unit = _bhel_unit()

    message = (
        f"BHEL VisitLog: Welcome {visitor_data.get('name','Visitor')}! "
        f"Your Gate Pass: {gate_pass}. "
        f"Visiting: {host_name}. "
        f"Entry: {gate}. "
        f"Please wear your badge at all times. "
        f"Helpline: {_security_helpline()} -{unit}"
    )

    # Trim to 160 chars (standard SMS limit)
    if len(message) > 160:
        message = message[:157] + "..."

    url = "https://www.fast2sms.com/dev/bulkV2"
    headers = {
        "authorization": api_key,
        "Content-Type": "application/json",
    }
    payload = {
        "route": "q",
        "message": message,
        "language": "english",
        "flash": 0,
        "numbers": contact,
    }

    try:
        resp = requests.post(url, json=payload, headers=headers, timeout=10)
        data = resp.json()
        if data.get("return") is True:
            return True, "SMS sent successfully"
        else:
            return False, f"Fast2SMS error: {data.get('message', 'Unknown error')}"
    except requests.Timeout:
        return False, "SMS gateway timeout"
    except Exception as e:
        return False, f"SMS error: {e}"


# ─────────────────────────────────────────────
# OVERSTAY ALERT EMAIL
# ─────────────────────────────────────────────

def send_overstay_alert(
    supervisor_email: str,
    visitor_data: dict,
    duration: str,
) -> Tuple[bool, str]:
    """
    Send overstay alert email to supervisor.
    Returns (success: bool, message: str).
    """
    if not _email_enabled():
        return True, "Email notifications disabled"

    sender = _get_secret("EMAIL_SENDER", "")
    password = _get_secret("EMAIL_PASSWORD", "")

    if not sender or not password:
        return False, "Email credentials not configured"

    visitor_name = visitor_data.get("name", "Unknown Visitor")
    gate_pass = visitor_data.get("gate_pass", "—")

    body_html = f"""
    <div style="background:#FFF3CD;border-left:4px solid #E8601C;padding:12px 16px;
                border-radius:4px;margin-bottom:20px;">
      <strong style="color:#8a4500;">⚠️ OVERSTAY ALERT</strong><br>
      <span style="color:#6b3500;font-size:13px;">
        Visitor has exceeded the 4-hour allowed duration on BHEL premises.
      </span>
    </div>

    <h2 style="color:#CC0000;margin-top:0;">Visitor Overstay Detected</h2>
    <p style="color:#444;font-size:14px;">
      The following visitor has been on premises for <strong style="color:#CC0000;">{duration}</strong>
      and has exceeded the permitted 4-hour limit.
    </p>

    {_visitor_table(visitor_data)}

    <div style="background:#CC0000;border-radius:8px;padding:14px 20px;margin:20px 0;text-align:center;">
      <p style="color:#fff;font-size:13px;margin:0 0 4px;">TIME ON PREMISES</p>
      <p style="color:#fff;font-size:22px;font-weight:bold;margin:0;">{duration}</p>
    </div>

    <p style="color:#666;font-size:13px;">
      Please verify with the host department and take appropriate action.<br>
      Gate Pass: <strong>{gate_pass}</strong>
    </p>
    """

    html_content = _base_html(
        title=f"Overstay Alert — {visitor_name}",
        header_color="#CC0000",
        body_html=body_html,
    )

    subject = f"[VisitLog] ⚠️ OVERSTAY ALERT — {visitor_name} | {gate_pass}"

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"VisitLog — BHEL Security <{sender}>"
    msg["To"] = supervisor_email
    msg.attach(MIMEText(html_content, "html"))

    try:
        context = ssl.create_default_context()
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(sender, password)
            server.sendmail(sender, supervisor_email, msg.as_string())
        return True, "Overstay alert sent"
    except Exception as e:
        return False, f"Overstay alert error: {e}"


# ─────────────────────────────────────────────
# EMAIL TEST
# ─────────────────────────────────────────────

def send_test_email(recipient: str) -> Tuple[bool, str]:
    """Send a test email to verify SMTP configuration."""
    test_visitor = {
        "name": "Test Visitor",
        "gate_pass": "BHEL-TEST1",
        "contact": "9999999999",
        "host_name": "Test Host",
        "host_email": recipient,
        "department": "Information Technology",
        "visit_purpose": "Testing",
        "gate": "Gate 1 — Main Entrance",
        "shift": "Morning",
        "visitor_type": "Individual",
        "checkin_time": "2024-01-01 10:00:00",
    }
    return send_host_email(recipient, test_visitor)
