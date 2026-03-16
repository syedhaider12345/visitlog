"""
app.py — VisitLog Main Application
Visitor Management System for BHEL (Bharat Heavy Electricals Limited)
A Government of India Enterprise

Run: streamlit run app.py
"""

import io
import time
import base64
from datetime import datetime, timezone, timedelta

import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from PIL import Image

from database import (
    init_db, add_visitor, checkout_visitor,
    get_visitor_by_gate_pass, get_visitor_by_contact,
    get_all_visitors, get_currently_inside, get_stats,
    get_daily_counts, get_hourly_distribution,
    get_purpose_breakdown, get_gate_breakdown,
    get_dept_breakdown, get_shift_breakdown, get_top_hosts,
    add_pre_registration, get_pre_registration_by_contact,
    get_all_pre_registrations, mark_pre_registration_arrived,
    expire_old_pre_registrations,
    is_blacklisted, add_to_blacklist, remove_from_blacklist, get_blacklist,
    add_audit_log, get_audit_log, delete_old_records,
)
from utils import (
    generate_gate_pass, generate_qr_code, compress_image, decode_image,
    now_str, today_str, today_display, format_duration, is_overstay,
    get_current_shift, is_valid_indian_mobile, generate_visitor_badge,
    DEPARTMENTS, GATES, PURPOSES, VISITOR_TYPES, VEHICLE_TYPES, image_to_bytes,
)
from notifications import send_host_email, send_visitor_sms, send_test_email

IST = timezone(timedelta(hours=5, minutes=30))

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────

st.set_page_config(
    page_title="VisitLog — BHEL Visitor Management",
    page_icon="🏭",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ─────────────────────────────────────────────
# GLOBAL CSS
# ─────────────────────────────────────────────

def inject_css():
    st.markdown("""
    <style>
    /* ── Base — white theme ── */
    [data-testid="stAppViewContainer"] { background: #F5F7FA; }
    [data-testid="stSidebar"] {
        background: #FFFFFF;
        border-right: 2px solid #DDE3EE;
        box-shadow: 2px 0 12px rgba(0,48,135,0.08);
    }
    [data-testid="stSidebar"] p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] div { color: #1A2E5A; }
    /* Sidebar BHEL logo span stays WHITE — not overridden */
    [data-testid="stSidebar"] span { color: inherit; }
    /* Sidebar nav buttons — blue bg, ALWAYS white text */
    [data-testid="stSidebar"] .stButton > button {
        background: linear-gradient(135deg, #003087, #1565C0) !important;
        color: #FFFFFF !important;
        font-weight: 700 !important;
        border: none !important;
        border-radius: 7px !important;
        letter-spacing: 0.3px !important;
    }
    [data-testid="stSidebar"] .stButton > button:hover {
        background: linear-gradient(135deg, #1565C0, #1976D2) !important;
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] .stButton > button p,
    [data-testid="stSidebar"] .stButton > button span,
    [data-testid="stSidebar"] .stButton > button div {
        color: #FFFFFF !important;
    }
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 { color: #003087 !important; font-weight: 700 !important; }
    [data-testid="stSidebar"] p { color: #6B7FA3 !important; font-size: 11px !important; }
    .block-container { padding-top: 20px !important; }

    /* ── BHEL Header Banner ── */
    .bhel-banner {
        background: linear-gradient(135deg, #002060 0%, #003087 60%, #004080 100%);
        padding: 14px 24px;
        border-radius: 0 0 10px 10px;
        display: flex;
        align-items: center;
        justify-content: space-between;
        box-shadow: 0 4px 20px rgba(0,48,135,0.4);
        margin-bottom: 0;
    }
    .bhel-logo-circle {
        background: #E8601C;
        color: #fff;
        border-radius: 50%;
        width: 52px; height: 52px;
        display: flex; align-items: center; justify-content: center;
        font-weight: 900; font-size: 13px;
        flex-shrink: 0;
        box-shadow: 0 0 12px rgba(232,96,28,0.5);
    }
    .bhel-title-block { margin-left: 14px; }
    .bhel-name-en {
        color: #ffffff; font-size: 18px; font-weight: 700;
        letter-spacing: 0.3px; line-height: 1.2;
    }
    .bhel-name-hi { color: #b0c8f0; font-size: 12px; margin-top: 2px; }
    .bhel-subtitle { color: #FFD700; font-size: 11px; margin-top: 3px; }
    .bhel-right-block { text-align: right; }
    .bhel-clock { color: #FFD700; font-size: 13px; font-weight: 600; font-family: monospace; }
    .bhel-shift { color: #b0c8f0; font-size: 11px; margin-top: 4px; }

    /* ── Tricolor Bar ── */
    .tricolor-bar {
        height: 4px;
        background: linear-gradient(to right, #FF9933 33%, #ffffff 33% 66%, #138808 66%);
        margin-bottom: 20px;
    }

    /* ── Metric Cards ── */
    .mc-row { display: flex; gap: 16px; margin: 16px 0; flex-wrap: wrap; }
    .mc {
        background: linear-gradient(135deg, #0D1B35, #0a1525);
        border: 1px solid var(--mc-color, #E8601C);
        border-top: 3px solid var(--mc-color, #E8601C);
        border-radius: 10px;
        padding: 16px 20px;
        flex: 1; min-width: 150px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
    }
    .mc-value {
        font-size: 32px; font-weight: 800;
        color: var(--mc-color, #E8601C);
        line-height: 1.1; font-family: monospace;
    }
    .mc-label { font-size: 12px; color: #b0c8f0; margin-top: 4px; text-transform: uppercase; letter-spacing: 0.5px; }
    .mc-icon { font-size: 22px; float: right; opacity: 0.7; }

    /* ── Gate Pass Card ── */
    .gp-card {
        background: linear-gradient(135deg, #002060, #003087);
        border: 1px solid #1e3a6e;
        border-top: 3px solid #E8601C;
        border-radius: 12px;
        padding: 24px 28px;
        box-shadow: 0 8px 32px rgba(0,48,135,0.4);
        margin: 16px 0;
    }
    .gp-code {
        font-family: 'Courier New', monospace;
        font-size: 28px;
        font-weight: 900;
        color: #FFD700;
        letter-spacing: 4px;
        text-align: center;
        background: rgba(0,0,0,0.3);
        border-radius: 8px;
        padding: 12px;
        margin: 12px 0;
    }
    .gp-label { color: #b0c8f0; font-size: 11px; text-transform: uppercase; letter-spacing: 1px; text-align: center; }
    .gp-row { display: flex; justify-content: space-between; margin-top: 12px; gap: 8px; flex-wrap: wrap; }
    .gp-field { flex: 1; min-width: 120px; }
    .gp-field-label { color: #7a9cc0; font-size: 10px; text-transform: uppercase; letter-spacing: 0.5px; }
    .gp-field-value { color: #e8f0fe; font-size: 13px; font-weight: 600; margin-top: 2px; }

    /* ── Status Pills ── */
    .pill {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 20px;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .pin  { background: #0a3d1f; color: #4ade80; border: 1px solid #166534; }
    .pout { background: #1f2937; color: #9ca3af; border: 1px solid #374151; }
    .pov  { background: #3d0a0a; color: #f87171; border: 1px solid #7f1d1d; }
    .ppend { background: #1a2d0a; color: #86efac; border: 1px solid #166534; }
    .parr  { background: #0a1f3d; color: #93c5fd; border: 1px solid #1e3a8a; }
    .pexp  { background: #2a1a0a; color: #fdba74; border: 1px solid #7c2d12; }

    /* ── Action Cards ── */
    .action-card {
        background: linear-gradient(135deg, #0D1B35, #0a1525);
        border: 1px solid #1e3a6e;
        border-radius: 12px;
        padding: 24px;
        text-align: center;
        transition: all 0.2s;
        cursor: pointer;
    }
    .action-card:hover { border-color: #E8601C; transform: translateY(-2px); }
    .action-icon { font-size: 40px; margin-bottom: 10px; }
    .action-title { color: #ffffff; font-size: 17px; font-weight: 700; margin-bottom: 6px; }
    .action-desc { color: #7a9cc0; font-size: 12px; }

    /* ── Section Header ── */
    .section-header {
        border-left: 4px solid #003087;
        padding-left: 12px;
        margin: 24px 0 16px;
    }
    .section-header h3 { color: #003087; margin: 0; font-size: 18px; font-weight: 700; }
    .section-header p { color: #7a9cc0; margin: 4px 0 0; font-size: 12px; }

    /* ── Visitor Card (Currently Inside) ── */
    .visitor-card {
        background: #0D1B35;
        border: 1px solid #1e3a6e;
        border-radius: 10px;
        padding: 16px;
        margin-bottom: 12px;
    }
    .visitor-card-overstay { border-color: #7f1d1d !important; background: #1a0a0a !important; }

    /* ── Table styling ── */
    .dataframe { background: #0D1B35 !important; color: #F0F2F6 !important; }
    div[data-testid="stDataFrame"] table { color: #F0F2F6 !important; }

    /* ── Form inputs ── */
    .stTextInput input, .stSelectbox select, .stTextArea textarea {
        background: #0D1B35 !important;
        color: #F0F2F6 !important;
        border-color: #1e3a6e !important;
    }
    .stTextInput label, .stSelectbox label, .stTextArea label {
        color: #b0c8f0 !important;
        font-size: 13px !important;
    }

    /* ── Buttons — BHEL Blue ── */
    .stButton > button {
        background: linear-gradient(135deg, #003087, #1565C0) !important;
        color: white !important;
        border: none !important;
        border-radius: 6px !important;
        font-weight: 600 !important;
        transition: all 0.2s !important;
    }
    .stButton > button:hover {
        background: linear-gradient(135deg, #1565C0, #1976D2) !important;
        box-shadow: 0 4px 12px rgba(21,101,192,0.4) !important;
    }

    /* ── Footer ── */
    .bhel-footer {
        background: linear-gradient(135deg, #002060, #003087);
        border-top: 1px solid #1e3a6e;
        border-radius: 10px;
        padding: 16px 24px;
        margin-top: 40px;
        text-align: center;
    }
    .bhel-footer p { color: #7a9cc0; font-size: 11px; margin: 3px 0; }
    .bhel-footer .helpline { color: #FFD700; font-weight: 600; font-size: 13px; }

    /* ── Sidebar ── */
    .sidebar-brand {
        text-align: center;
        padding: 20px 0 16px;
        border-bottom: 1px solid #1e3a6e;
        margin-bottom: 16px;
    }
    .sidebar-logo {
        background: #E8601C;
        color: #fff;
        border-radius: 50%;
        width: 56px; height: 56px;
        display: flex; align-items: center; justify-content: center;
        font-weight: 900; font-size: 14px;
        margin: 0 auto 10px;
        box-shadow: 0 0 16px rgba(232,96,28,0.5);
    }
    .sidebar-brand-name {
        color: #ffffff; font-size: 20px; font-weight: 800;
        letter-spacing: 1px;
    }
    .sidebar-brand-sub { color: #7a9cc0; font-size: 10px; margin-top: 3px; }
    .sidebar-user-badge {
        background: #0D1B35;
        border: 1px solid #1e3a6e;
        border-radius: 8px;
        padding: 10px 14px;
        margin: 12px 0;
        font-size: 12px;
        color: #b0c8f0;
    }

    /* ── Alert box ── */
    .alert-red {
        background: #3d0a0a; border: 1px solid #7f1d1d; border-radius: 8px;
        padding: 12px 16px; color: #fca5a5; margin: 12px 0;
    }
    .alert-green {
        background: #0a3d1f; border: 1px solid #166534; border-radius: 8px;
        padding: 12px 16px; color: #86efac; margin: 12px 0;
    }
    .alert-yellow {
        background: #3d2a00; border: 1px solid #854d0e; border-radius: 8px;
        padding: 12px 16px; color: #fde68a; margin: 12px 0;
    }

    /* ── Divider ── */
    hr { border-color: #1e3a6e !important; }

    /* ── Role chip ── */
    .role-chip {
        display: inline-block; padding: 2px 10px;
        border-radius: 20px; font-size: 11px; font-weight: 700;
        background: #1e3a6e; color: #93c5fd;
    }
    .role-chip.manager { background: #3d1a00; color: #fb923c; }
    .role-chip.supervisor { background: #1a3d00; color: #86efac; }

    /* stHide hamburger */
    #MainMenu {visibility: hidden;}
    </style>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# BHEL HEADER BANNER
# ─────────────────────────────────────────────

def render_header():
    """Render BHEL header banner."""
    now   = datetime.now(IST)
    clock = now.strftime("%d %b %Y  |  %I:%M %p IST")
    shift = get_current_shift()
    sicon = {"Morning":"🌅","Evening":"🌆","Night":"🌙"}.get(shift,"🔄")
    unit  = _safe_secret("BHEL_UNIT", "Corporate Office")
    city  = _safe_secret("BHEL_CITY", "New Delhi")

    # Spacer pushes banner below Streamlit's top clip boundary
    st.markdown(
        "<div style='height:18px;background:#F5F7FA;margin:0;padding:0;'></div>",
        unsafe_allow_html=True
    )

    banner = (
        "<div style='background:linear-gradient(135deg,#002575,#003087,#1565C0);"
        "padding:12px 28px;border-radius:0 0 12px 12px;"
        "display:flex;align-items:center;justify-content:space-between;"
        "border-bottom:4px solid #FFD700;box-shadow:0 3px 16px rgba(0,48,135,0.25);'>"
        "<div style='display:flex;align-items:center;gap:16px;'>"
        "<div style='background:#003087;border:3px solid #fff;border-radius:5px;"
        "width:88px;height:46px;display:flex;flex-direction:column;"
        "align-items:center;justify-content:center;position:relative;overflow:hidden;'>"
        "<span style='color:#fff;font-family:Arial Black,Impact,sans-serif;"
        "font-size:21px;font-weight:900;letter-spacing:3px;padding-bottom:5px;'>BHEL</span>"
        "<div style='position:absolute;bottom:0;left:0;right:0;height:6px;background:#FFD700;'></div>"
        "</div>"
        "<div>"
        "<div style='color:#fff;font-size:18px;font-weight:800;'>Bharat Heavy Electricals Limited</div>"
        "<div style='color:#ccdeff;font-size:12px;margin-top:1px;'>भारत हेवी इलेक्ट्रिकल्स लिमिटेड</div>"
        f"<div style='color:#FFD700;font-size:11px;margin-top:3px;font-weight:600;'>⭐ A Government of India Enterprise · {unit}, {city}</div>"
        "</div></div>"
        f"<div style='text-align:right;'>"
        f"<div style='color:#FFD700;font-size:13px;font-weight:700;font-family:monospace;'>🕐 {clock}</div>"
        f"<div style='color:#ccdeff;font-size:11px;margin-top:4px;'>{sicon} Current Shift: <strong>{shift}</strong></div>"
        "</div></div>"
        "<div style='height:5px;background:linear-gradient(to right,#FF9933 33%,#fff 33% 66%,#138808 66%);margin-bottom:22px;'></div>"
    )
    st.markdown(banner, unsafe_allow_html=True)


# ─────────────────────────────────────────────
# BHEL FOOTER
# ─────────────────────────────────────────────

def render_footer():
    address = _safe_secret("BHEL_ADDRESS", "BHEL House, Siri Fort, New Delhi – 110049")
    helpline = _safe_secret("SECURITY_HELPLINE", "1800-XXX-XXXX")
    st.markdown(f"""
    <div class="bhel-footer">
      <p>📍 {address}</p>
      <p class="helpline">🔐 Security Helpline: {helpline} &nbsp;|&nbsp; visitlog@bhel.in</p>
      <p>VisitLog — Visitor Management System &nbsp;·&nbsp; Powered by BHEL Security Department</p>
    </div>
    """, unsafe_allow_html=True)


def _safe_secret(key: str, default: str = "") -> str:
    try:
        return st.secrets[key]
    except Exception:
        return default


# ─────────────────────────────────────────────
# SESSION STATE INIT
# ─────────────────────────────────────────────

def init_session_state():
    defaults = {
        "logged_in": False,
        "role": None,
        "username": None,
        "login_attempts": 0,
        "lockout_until": None,
        "page": "home",
        "last_gate_pass": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


# ─────────────────────────────────────────────
# ROLE ACCESS
# ─────────────────────────────────────────────

ROLE_LEVELS = {"receptionist": 1, "supervisor": 2, "manager": 3}


def has_access(min_role: str) -> bool:
    if not st.session_state.get("logged_in"):
        return False
    user_level = ROLE_LEVELS.get(st.session_state.get("role", ""), 0)
    required = ROLE_LEVELS.get(min_role, 99)
    return user_level >= required


def require_role(min_role: str):
    if not has_access(min_role):
        if not st.session_state.get("logged_in"):
            st.warning("🔐 Please log in via **Staff Login** to access this section.")
        else:
            st.error(f"⛔ Access Denied — {min_role.title()} or higher role required.")
        st.stop()


# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────

def render_sidebar():
    with st.sidebar:
        # Brand
        st.markdown("""
        <div style="text-align:center;padding:14px 8px 12px 8px;
                    border-bottom:1px solid #DDE3EE;margin-bottom:12px;">
          <div style="background:#003087;border:3px solid #003087;
                      border-radius:6px;width:80px;height:42px;
                      position:relative;overflow:hidden;
                      box-shadow:0 2px 8px rgba(0,48,135,0.3);
                      display:inline-block;">
            <span style="position:absolute;top:50%;left:50%;
                         transform:translate(-50%,-60%);
                         color:#FFFFFF;font-family:Arial Black,Impact,sans-serif;
                         font-size:20px;font-weight:900;letter-spacing:3px;
                         white-space:nowrap;-webkit-text-fill-color:#FFFFFF;">BHEL</span>
            <div style="position:absolute;bottom:0;left:0;right:0;
                        height:6px;background:#FFD700;"></div>
          </div>
          <div style="color:#003087;font-size:18px;font-weight:900;
                      letter-spacing:1px;margin-top:8px;line-height:1;">VisitLog</div>
          <div style="color:#6B7FA3;font-size:10px;margin-top:3px;">
            Visitor Management System</div>
        </div>
        """, unsafe_allow_html=True)

        # Navigation
        st.markdown("**Navigation**")
        pages_public = {
            "🏠 Home": "home",
            "👋 Check In": "checkin",
            "🚪 Check Out": "checkout",
            "📅 Pre-Register": "preregister",
            "🔐 Staff Login": "login",
        }
        pages_staff = {
            "📊 Dashboard": "dashboard",
            "📋 Visitor Log": "visitorlog",
            "🏃 Currently Inside": "inside",
        }
        pages_supervisor = {
            "🚫 Blacklist": "blacklist",
            "🗒️ Audit Log": "auditlog",
        }
        pages_manager = {
            "📈 Analytics": "analytics",
            "⚙️ Settings": "settings",
        }

        for label, key in pages_public.items():
            if st.button(label, key=f"nav_{key}", use_container_width=True):
                st.session_state.page = key
                st.rerun()

        if has_access("receptionist"):
            st.markdown("---")
            st.markdown("**Staff Pages**")
            for label, key in pages_staff.items():
                if st.button(label, key=f"nav_{key}", use_container_width=True):
                    st.session_state.page = key
                    st.rerun()

        if has_access("supervisor"):
            for label, key in pages_supervisor.items():
                if st.button(label, key=f"nav_{key}", use_container_width=True):
                    st.session_state.page = key
                    st.rerun()

        if has_access("manager"):
            for label, key in pages_manager.items():
                if st.button(label, key=f"nav_{key}", use_container_width=True):
                    st.session_state.page = key
                    st.rerun()

        # User info
        st.markdown("---")
        if st.session_state.logged_in:
            role = st.session_state.role or "unknown"
            username = st.session_state.username or "—"
            role_class = {"manager": "manager", "supervisor": "supervisor"}.get(role, "")
            st.markdown(f"""
            <div class="sidebar-user-badge">
              👤 <strong>{username}</strong><br>
              <span class="role-chip {role_class}">{role.title()}</span>
            </div>
            """, unsafe_allow_html=True)
            if st.button("🚪 Logout", use_container_width=True):
                add_audit_log("LOGOUT", f"User {username} logged out", username)
                st.session_state.logged_in = False
                st.session_state.role = None
                st.session_state.username = None
                st.session_state.page = "home"
                st.rerun()
        else:
            st.markdown("""
            <div class="sidebar-user-badge">
              🔓 Not logged in<br>
              <span style="font-size:10px;color:#6b7280;">Public access only</span>
            </div>
            """, unsafe_allow_html=True)

        # Shift & time
        st.markdown("---")
        shift = get_current_shift()
        st.markdown(f"<div style='text-align:center;color:#7a9cc0;font-size:11px;'>Shift: <strong style='color:#FFD700;'>{shift}</strong><br>{today_display()}</div>", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# PAGE 1 — HOME
# ─────────────────────────────────────────────

def page_home():
    render_header()

    # Hero section
    st.markdown("""
    <div style="text-align:center;padding:40px 0 20px;">
      <div style="font-size:52px;margin-bottom:12px;">🏭</div>
      <h1 style="color:#003087;font-size:48px;font-weight:900;margin:0;letter-spacing:1px;">
        Visit<span style="color:#E8601C;">Log</span>
      </h1>
      <p style="color:#6B7FA3;font-size:16px;margin:10px 0 4px;font-weight:500;">Visitor Management System</p>
      <p style="color:#003087;font-size:13px;font-weight:600;">
        भारत हेवी इलेक्ट्रिकल्स लिमिटेड — A Government of India Enterprise
      </p>
    </div>
    """, unsafe_allow_html=True)

    # Live stats
    try:
        stats = get_stats()
    except Exception:
        stats = {"today_total": 0, "currently_in": 0, "today_checkout": 0, "all_time": 0, "pending_prereg": 0}

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(f"""
        <div class="mc" style="--mc-color:#E8601C;">
          <span class="mc-icon">📅</span>
          <div class="mc-value">{stats.get('today_total',0)}</div>
          <div class="mc-label">Today's Visitors</div>
        </div>""", unsafe_allow_html=True)
    with c2:
        st.markdown(f"""
        <div class="mc" style="--mc-color:#22c55e;">
          <span class="mc-icon">🏃</span>
          <div class="mc-value">{stats.get('currently_in',0)}</div>
          <div class="mc-label">Currently Inside</div>
        </div>""", unsafe_allow_html=True)
    with c3:
        st.markdown(f"""
        <div class="mc" style="--mc-color:#60a5fa;">
          <span class="mc-icon">✅</span>
          <div class="mc-value">{stats.get('today_checkout',0)}</div>
          <div class="mc-label">Checked Out Today</div>
        </div>""", unsafe_allow_html=True)
    with c4:
        st.markdown(f"""
        <div class="mc" style="--mc-color:#a78bfa;">
          <span class="mc-icon">📊</span>
          <div class="mc-value">{stats.get('all_time',0)}</div>
          <div class="mc-label">All-Time Visitors</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Action cards
    st.markdown("""
    <div class="section-header">
      <h3>Quick Actions</h3>
      <p>Select an action to get started</p>
    </div>
    """, unsafe_allow_html=True)

    a1, a2, a3 = st.columns(3)
    with a1:
        st.markdown("""
        <div class="action-card">
          <div class="action-icon">👋</div>
          <div class="action-title">Check In</div>
          <div class="action-desc">Register a new visitor or walk-in</div>
        </div>""", unsafe_allow_html=True)
        if st.button("➜ Go to Check In", use_container_width=True, key="home_checkin"):
            st.session_state.page = "checkin"
            st.rerun()

    with a2:
        st.markdown("""
        <div class="action-card">
          <div class="action-icon">🚪</div>
          <div class="action-title">Check Out</div>
          <div class="action-desc">Process visitor departure</div>
        </div>""", unsafe_allow_html=True)
        if st.button("➜ Go to Check Out", use_container_width=True, key="home_checkout"):
            st.session_state.page = "checkout"
            st.rerun()

    with a3:
        st.markdown("""
        <div class="action-card">
          <div class="action-icon">📅</div>
          <div class="action-title">Pre-Register</div>
          <div class="action-desc">Register expected visitors in advance</div>
        </div>""", unsafe_allow_html=True)
        if st.button("➜ Pre-Register Visitor", use_container_width=True, key="home_prereg"):
            st.session_state.page = "preregister"
            st.rerun()

    # About section
    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div style="background:#0D1B35;border:1px solid #1e3a6e;border-radius:10px;padding:20px 24px;margin:8px 0;">
      <h4 style="color:#E8601C;margin:0 0 10px;">About VisitLog</h4>
      <p style="color:#b0c8f0;font-size:13px;line-height:1.7;margin:0;">
        VisitLog digitises and automates the traditional manual visitor logbook process for BHEL facilities.
        It provides real-time check-in/check-out, automated email &amp; SMS notifications, QR-code gate passes,
        printable visitor badges, role-based access control, pre-registration, overstay alerts,
        emergency muster reports, bilingual interface (Hindi &amp; English), and a 7-chart analytics dashboard.
      </p>
    </div>
    """, unsafe_allow_html=True)

    render_footer()


# ─────────────────────────────────────────────
# PAGE 2 — CHECK IN
# ─────────────────────────────────────────────

def page_checkin():
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>👋 Visitor Check In</h3>
      <p>विज़िटर चेक इन | Register a new visitor at BHEL premises</p>
    </div>
    """, unsafe_allow_html=True)

    # Auto-fill from pre-registration
    st.markdown("**Auto-Fill from Pre-Registration**")
    autofill_mobile = st.text_input(
        "Enter mobile number to auto-fill (if pre-registered)",
        placeholder="10-digit mobile number",
        key="autofill_mobile",
    )
    prereg_data = None
    if autofill_mobile and is_valid_indian_mobile(autofill_mobile):
        prereg_data = get_pre_registration_by_contact(autofill_mobile)
        if prereg_data:
            st.success(f"✅ Pre-registration found for **{prereg_data['visitor_name']}** — fields auto-filled below.")
        else:
            st.info("ℹ️ No pending pre-registration found. Please fill in the form manually.")

    st.markdown("---")

    with st.form("checkin_form", clear_on_submit=False):
        st.markdown("##### विज़िटर विवरण | Visitor Details")

        col1, col2 = st.columns(2)
        with col1:
            name = st.text_input(
                "पूरा नाम / Full Name *",
                value=prereg_data["visitor_name"] if prereg_data else "",
                placeholder="Enter visitor's full name",
            )
            mobile = st.text_input(
                "मोबाइल नंबर / Mobile Number * (10 digits, starts 6–9)",
                value=prereg_data["visitor_contact"] if prereg_data else autofill_mobile,
                placeholder="e.g. 9876543210",
                max_chars=10,
            )
            host_name = st.text_input(
                "मेज़बान नाम / Host Name *",
                value=prereg_data["host_name"] if prereg_data else "",
                placeholder="Name of BHEL employee being visited",
            )
            host_email = st.text_input(
                "मेज़बान ईमेल / Host Email (for notification)",
                value=prereg_data["host_email"] if prereg_data else "",
                placeholder="host@bhel.in",
            )

        with col2:
            department = st.selectbox(
                "विभाग / Department *",
                DEPARTMENTS,
                index=DEPARTMENTS.index(prereg_data["department"]) if prereg_data and prereg_data.get("department") in DEPARTMENTS else 0,
            )
            gate = st.selectbox(
                "प्रवेश द्वार / Entry Gate *",
                GATES,
                index=GATES.index(prereg_data["gate"]) if prereg_data and prereg_data.get("gate") in GATES else 0,
            )
            purpose = st.selectbox(
                "यात्रा का उद्देश्य / Purpose of Visit *",
                PURPOSES,
                index=PURPOSES.index(prereg_data["visit_purpose"]) if prereg_data and prereg_data.get("visit_purpose") in PURPOSES else 0,
            )
            visitor_type = st.selectbox("विज़िटर प्रकार / Visitor Type", VISITOR_TYPES)

        st.markdown("##### वाहन जानकारी | Vehicle Details")
        vc1, vc2 = st.columns(2)
        with vc1:
            vehicle_type = st.selectbox("वाहन प्रकार / Vehicle Type", VEHICLE_TYPES)
        with vc2:
            vehicle_number = st.text_input(
                "वाहन नंबर / Vehicle Number",
                placeholder="e.g. UP14 AB 1234 (leave blank if none)",
            )

        st.markdown("##### फ़ोटो और पहचान | Photo & ID")
        ph1, ph2 = st.columns(2)
        with ph1:
            camera_photo = st.camera_input("📷 Capture Visitor Photo")
        with ph2:
            id_proof_file = st.file_uploader(
                "🪪 Upload ID Proof (Aadhaar / PAN)",
                type=["jpg", "jpeg", "png", "pdf"],
                help="Max 10 MB",
            )

        notes = st.text_area(
            "नोट्स / Additional Notes",
            value=prereg_data["notes"] if prereg_data else "",
            placeholder="Any additional information...",
            height=80,
        )

        submitted = st.form_submit_button("✅ Complete Check In", use_container_width=True)

    if submitted:
        # Validations
        errors = []
        if not name.strip():
            errors.append("Visitor name is required.")
        if not is_valid_indian_mobile(mobile):
            errors.append("Invalid mobile number. Must be 10 digits starting with 6–9.")
        if not host_name.strip():
            errors.append("Host name is required.")

        if errors:
            for e in errors:
                st.error(f"❌ {e}")
            return

        # Blacklist check
        if is_blacklisted(mobile):
            st.markdown("""
            <div class="alert-red">
              🚫 <strong>ENTRY DENIED</strong> — This contact number is on the BHEL blacklist.<br>
              Please contact the Security Supervisor immediately.
            </div>
            """, unsafe_allow_html=True)
            add_audit_log(
                "BLACKLIST_DENIED",
                f"Blacklisted visitor denied entry: {name} ({mobile})",
                st.session_state.get("username", "reception"),
            )
            return

        # Process photo
        photo_b64 = ""
        if camera_photo:
            photo_b64 = compress_image(camera_photo.getvalue())
        elif id_proof_file and id_proof_file.type.startswith("image/"):
            # fallback: use ID proof image as photo if no camera
            pass

        # Process ID proof
        id_proof_b64 = ""
        if id_proof_file:
            id_proof_b64 = compress_image(id_proof_file.getvalue())

        # Generate gate pass
        gate_pass = generate_gate_pass()
        shift = get_current_shift()
        checked_in_by = st.session_state.get("username", "system")

        # Save to DB
        success = add_visitor(
            name=name.strip(),
            contact=mobile.strip(),
            host_name=host_name.strip(),
            host_email=host_email.strip(),
            department=department,
            visit_purpose=purpose,
            gate=gate,
            shift=shift,
            gate_pass=gate_pass,
            photo=photo_b64,
            id_proof=id_proof_b64,
            vehicle_number=vehicle_number.strip(),
            vehicle_type=vehicle_type,
            visitor_type=visitor_type,
            notes=notes.strip(),
            checked_in_by=checked_in_by,
        )

        if not success:
            st.error("❌ Database error. Please try again.")
            return

        # Mark pre-registration arrived
        if prereg_data:
            mark_pre_registration_arrived(mobile.strip())

        # Audit log
        add_audit_log(
            "CHECKIN",
            f"{name} ({mobile}) checked in via {gate} | Gate Pass: {gate_pass}",
            checked_in_by,
        )

        visitor_data = {
            "name": name.strip(),
            "contact": mobile.strip(),
            "host_name": host_name.strip(),
            "host_email": host_email.strip(),
            "department": department,
            "visit_purpose": purpose,
            "gate": gate,
            "shift": shift,
            "gate_pass": gate_pass,
            "visitor_type": visitor_type,
            "checkin_time": datetime.now(IST).isoformat(),
            "photo": photo_b64,
        }

        # Notifications
        if host_email.strip():
            email_ok, email_msg = send_host_email(host_email.strip(), visitor_data)
        send_visitor_sms(mobile.strip(), visitor_data)

        # Show gate pass card
        st.balloons()
        st.markdown(f"""
        <div class="gp-card">
          <div class="gp-label">✅ Check-In Successful — BHEL Visitor Gate Pass</div>
          <div class="gp-code">{gate_pass}</div>
          <div class="gp-row">
            <div class="gp-field">
              <div class="gp-field-label">Visitor Name</div>
              <div class="gp-field-value">{name.strip()}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Mobile</div>
              <div class="gp-field-value">{mobile}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Host</div>
              <div class="gp-field-value">{host_name.strip()}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Department</div>
              <div class="gp-field-value">{department}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Entry Gate</div>
              <div class="gp-field-value">{gate}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Shift</div>
              <div class="gp-field-value">{shift}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Check-In Time</div>
              <div class="gp-field-value">{now_str()}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Visitor Type</div>
              <div class="gp-field-value">{visitor_type}</div>
            </div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        # QR code + downloads
        qr_data = f"BHEL-VISITLOG|{gate_pass}|{name.strip()}|{mobile}"
        qr_bytes = generate_qr_code(qr_data)

        dc1, dc2, dc3 = st.columns(3)
        with dc1:
            st.image(qr_bytes, caption="Scan QR Code", width=180)
        with dc2:
            st.download_button(
                "📥 Download QR Code (PNG)",
                data=qr_bytes,
                file_name=f"{gate_pass}_QR.png",
                mime="image/png",
                use_container_width=True,
            )
        with dc3:
            pdf_bytes = generate_visitor_badge(visitor_data)
            st.download_button(
                "🖨️ Download Visitor Badge (PDF)",
                data=pdf_bytes,
                file_name=f"{gate_pass}_Badge.pdf",
                mime="application/pdf",
                use_container_width=True,
            )

        st.session_state.last_gate_pass = gate_pass

    render_footer()


# ─────────────────────────────────────────────
# PAGE 3 — CHECK OUT
# ─────────────────────────────────────────────

def page_checkout():
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>🚪 Visitor Check Out</h3>
      <p>विज़िटर चेक आउट | Process visitor departure</p>
    </div>
    """, unsafe_allow_html=True)

    gate_pass_input = st.text_input(
        "Enter Gate Pass Number",
        placeholder="e.g. BHEL-AB1234",
        value=st.session_state.get("last_gate_pass", ""),
    )

    if st.button("🔍 Search Visitor", use_container_width=False):
        if not gate_pass_input.strip():
            st.warning("Please enter a gate pass number.")
            return

        visitor = get_visitor_by_gate_pass(gate_pass_input.strip().upper())

        if not visitor:
            st.error("❌ Gate pass not found in the system.")
            return

        st.session_state["checkout_visitor"] = visitor

    # Show visitor if found
    visitor = st.session_state.get("checkout_visitor")
    if visitor:
        if visitor["status"] == "checked_out":
            checkout_time = visitor.get("checkout_time", "—")
            st.warning(f"⚠️ This visitor has already checked out at **{checkout_time}**.")
            st.session_state.pop("checkout_visitor", None)
            return

        duration = format_duration(visitor["checkin_time"])
        overstay = is_overstay(visitor["checkin_time"])

        st.markdown(f"""
        <div class="gp-card">
          <div class="gp-label">Visitor Summary</div>
          <div class="gp-code">{visitor['gate_pass']}</div>
          <div class="gp-row">
            <div class="gp-field">
              <div class="gp-field-label">Name</div>
              <div class="gp-field-value">{visitor['name']}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Mobile</div>
              <div class="gp-field-value">{visitor['contact']}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Host</div>
              <div class="gp-field-value">{visitor.get('host_name','—')}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Department</div>
              <div class="gp-field-value">{visitor.get('department','—')}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Entry Gate</div>
              <div class="gp-field-value">{visitor.get('gate','—')}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Check-In</div>
              <div class="gp-field-value">{str(visitor['checkin_time'])[:16]}</div>
            </div>
            <div class="gp-field">
              <div class="gp-field-label">Duration on Premises</div>
              <div class="gp-field-value" style="color:{'#f87171' if overstay else '#4ade80'}">
                {duration} {'⚠️ OVERSTAY' if overstay else ''}
              </div>
            </div>
          </div>
        </div>
        """, unsafe_allow_html=True)

        if overstay:
            st.markdown("""
            <div class="alert-red">
              ⚠️ <strong>OVERSTAY ALERT</strong> — This visitor has exceeded the 4-hour permitted duration.
              Please notify the host department and security supervisor.
            </div>
            """, unsafe_allow_html=True)

        if visitor.get("photo"):
            pil_img = decode_image(visitor["photo"])
            if pil_img:
                c1, c2 = st.columns([1, 4])
                with c1:
                    st.image(pil_img, width=120, caption="Visitor Photo")

        if st.button("✅ Confirm Check Out", use_container_width=True, type="primary"):
            ok = checkout_visitor(visitor["gate_pass"])
            if ok:
                st.success(f"✅ **{visitor['name']}** checked out successfully. Duration: **{duration}**")
                add_audit_log(
                    "CHECKOUT",
                    f"{visitor['name']} ({visitor['contact']}) checked out | Gate Pass: {visitor['gate_pass']} | Duration: {duration}",
                    st.session_state.get("username", "system"),
                )
                st.session_state.pop("checkout_visitor", None)
                st.session_state.last_gate_pass = None
            else:
                st.error("❌ Checkout failed. Please try again.")

    render_footer()


# ─────────────────────────────────────────────
# PAGE 4 — PRE-REGISTER
# ─────────────────────────────────────────────

def page_preregister():
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>📅 Pre-Registration</h3>
      <p>Register expected visitors before their arrival</p>
    </div>
    """, unsafe_allow_html=True)

    expire_old_pre_registrations()

    tab1, tab2 = st.tabs(["➕ Register New Visitor", "📋 Today's Pre-Registrations"])

    with tab1:
        with st.form("prereg_form", clear_on_submit=True):
            st.markdown("##### Visitor Information")
            c1, c2 = st.columns(2)
            with c1:
                pr_name = st.text_input("Visitor Full Name *", placeholder="Full name of expected visitor")
                pr_mobile = st.text_input("Visitor Mobile *", placeholder="10-digit mobile number", max_chars=10)
                pr_host = st.text_input("Host Name *", placeholder="BHEL employee name")
                pr_email = st.text_input("Host Email", placeholder="host@bhel.in")
            with c2:
                pr_dept = st.selectbox("Department *", DEPARTMENTS)
                pr_gate = st.selectbox("Expected Entry Gate", GATES)
                pr_purpose = st.selectbox("Purpose of Visit *", PURPOSES)
                pr_date = st.date_input("Expected Visit Date *", min_value=datetime.now(IST).date())
            pr_time = st.text_input("Expected Arrival Time", placeholder="e.g. 10:30 AM")
            pr_notes = st.text_area("Notes", placeholder="Any instructions for security...", height=80)

            pr_submitted = st.form_submit_button("📅 Register Visitor", use_container_width=True)

        if pr_submitted:
            errors = []
            if not pr_name.strip():
                errors.append("Visitor name required.")
            if not is_valid_indian_mobile(pr_mobile):
                errors.append("Valid 10-digit mobile number required.")
            if not pr_host.strip():
                errors.append("Host name required.")

            if errors:
                for e in errors:
                    st.error(f"❌ {e}")
            else:
                ok = add_pre_registration(
                    visitor_name=pr_name.strip(),
                    visitor_contact=pr_mobile.strip(),
                    host_name=pr_host.strip(),
                    host_email=pr_email.strip(),
                    department=pr_dept,
                    visit_purpose=pr_purpose,
                    expected_date=str(pr_date),
                    expected_time=pr_time.strip(),
                    gate=pr_gate,
                    notes=pr_notes.strip(),
                    created_by=st.session_state.get("username", "system"),
                )
                if ok:
                    st.success(f"✅ Pre-registration created for **{pr_name.strip()}** on **{pr_date}**.")
                    add_audit_log(
                        "PRE_REGISTER",
                        f"Pre-registration for {pr_name.strip()} ({pr_mobile}) on {pr_date}",
                        st.session_state.get("username", "system"),
                    )
                else:
                    st.error("❌ Failed to save pre-registration.")

    with tab2:
        filter_col1, filter_col2 = st.columns([2, 1])
        with filter_col1:
            show_date = st.date_input("Filter by date", value=datetime.now(IST).date(), key="prereg_date_filter")
        with filter_col2:
            if st.button("🔄 Refresh", key="prereg_refresh"):
                st.rerun()

        prereg_list = get_all_pre_registrations(str(show_date))

        if not prereg_list:
            st.info(f"No pre-registrations found for {show_date}.")
        else:
            st.markdown(f"**{len(prereg_list)} pre-registration(s) for {show_date}**")
            for pr in prereg_list:
                status = pr.get("status", "pending")
                status_class = {"pending": "ppend", "arrived": "parr", "expired": "pexp"}.get(status, "ppend")
                with st.expander(f"👤 {pr['visitor_name']} — {pr.get('host_name','—')} | {pr.get('expected_time','—')}"):
                    sc1, sc2 = st.columns(2)
                    with sc1:
                        st.write(f"**Mobile:** {pr['visitor_contact']}")
                        st.write(f"**Host:** {pr.get('host_name','—')}")
                        st.write(f"**Department:** {pr.get('department','—')}")
                    with sc2:
                        st.write(f"**Purpose:** {pr.get('visit_purpose','—')}")
                        st.write(f"**Gate:** {pr.get('gate','—')}")
                        st.markdown(f"**Status:** <span class='pill {status_class}'>{status.upper()}</span>", unsafe_allow_html=True)
                    if pr.get("notes"):
                        st.write(f"**Notes:** {pr['notes']}")

    render_footer()


# ─────────────────────────────────────────────
# PAGE 5 — STAFF LOGIN
# ─────────────────────────────────────────────

def page_login():
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>🔐 Staff Login</h3>
      <p>Authorised BHEL security staff only</p>
    </div>
    """, unsafe_allow_html=True)

    if st.session_state.logged_in:
        role = st.session_state.role
        username = st.session_state.username
        st.success(f"✅ Already logged in as **{username}** ({role.title()})")
        if st.button("🚪 Logout"):
            add_audit_log("LOGOUT", f"{username} logged out", username)
            st.session_state.logged_in = False
            st.session_state.role = None
            st.session_state.username = None
            st.rerun()
        render_footer()
        return

    # Lockout check
    lockout_until = st.session_state.get("lockout_until")
    if lockout_until and datetime.now(IST) < lockout_until:
        remaining = int((lockout_until - datetime.now(IST)).total_seconds())
        st.markdown(f"""
        <div class="alert-red">
          🔒 <strong>Account Locked</strong> — Too many failed attempts.<br>
          Try again in <strong>{remaining}</strong> seconds.
        </div>
        """, unsafe_allow_html=True)
        render_footer()
        return

    c1, c2, c3 = st.columns([1, 2, 1])
    with c2:
        st.markdown("""
        <div style="background:#003087;border:1px solid #1A3A6E;border-radius:12px;padding:28px 32px;margin-top:16px;box-shadow:0 4px 20px rgba(0,48,135,0.2);">
          <div style="text-align:center;margin-bottom:20px;">
            <div style="font-size:36px;">🔐</div>
            <h4 style="color:#ffffff;margin:8px 0 4px;font-size:20px;font-weight:700;">Staff Authentication</h4>
            <p style="color:#ccdeff;font-size:12px;margin:0;">Authorised Personnel Only</p>
          </div>
        """, unsafe_allow_html=True)

        role_choice = st.selectbox(
            "Select Role",
            ["Receptionist", "Supervisor", "Manager"],
            key="login_role",
        )
        username_input = st.text_input(
            "Username",
            placeholder=f"e.g. {role_choice.lower()[:4]}001",
            key="login_username",
        )
        password_input = st.text_input(
            "Password",
            type="password",
            placeholder="Enter your password",
            key="login_password",
        )

        attempts_left = 3 - st.session_state.get("login_attempts", 0)
        if attempts_left < 3:
            st.warning(f"⚠️ {attempts_left} attempt(s) remaining before lockout.")

        login_btn = st.button("🔓 Login", use_container_width=True)

        st.markdown("</div>", unsafe_allow_html=True)

    if login_btn:
        role_key = role_choice.lower()
        secret_keys = {
            "receptionist": "RECEPTIONIST_PASSWORD",
            "supervisor": "SUPERVISOR_PASSWORD",
            "manager": "MANAGER_PASSWORD",
        }
        defaults = {
            "receptionist": "bhel@rcpt2024",
            "supervisor": "bhel@supv2024",
            "manager": "bhel@mgr2024",
        }

        expected_password = _safe_secret(secret_keys[role_key], defaults[role_key])

        if not username_input.strip():
            st.error("❌ Username is required.")
        elif password_input == expected_password:
            st.session_state.logged_in = True
            st.session_state.role = role_key
            st.session_state.username = username_input.strip()
            st.session_state.login_attempts = 0
            st.session_state.lockout_until = None
            add_audit_log(
                "LOGIN",
                f"{username_input.strip()} logged in as {role_key}",
                username_input.strip(),
            )
            st.success(f"✅ Welcome, **{username_input.strip()}**! Logged in as **{role_choice}**.")
            time.sleep(0.5)
            st.session_state.page = "dashboard"
            st.rerun()
        else:
            st.session_state.login_attempts = st.session_state.get("login_attempts", 0) + 1
            if st.session_state.login_attempts >= 3:
                st.session_state.lockout_until = datetime.now(IST) + timedelta(minutes=5)
                st.error("🔒 **Account locked** for 5 minutes due to 3 failed attempts.")
            else:
                st.error(f"❌ Invalid credentials. {3 - st.session_state.login_attempts} attempt(s) left.")

    # Default credential hint (for demo)
    st.markdown("---")
    with st.expander("ℹ️ Default Credentials (Demo)"):
        st.code("""
Receptionist : any username  | bhel@rcpt2024
Supervisor   : any username  | bhel@supv2024
Manager      : any username  | bhel@mgr2024
        """)

    render_footer()


# ─────────────────────────────────────────────
# PAGE 6 — DASHBOARD
# ─────────────────────────────────────────────

def page_dashboard():
    require_role("receptionist")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>📊 Dashboard</h3>
      <p>Real-time overview of BHEL visitor activity</p>
    </div>
    """, unsafe_allow_html=True)

    stats = get_stats()

    # 5 metric cards
    # Clickable metric cards
    if "dash_view" not in st.session_state:
        st.session_state.dash_view = None

    c1, c2, c3, c4, c5 = st.columns(5)
    metrics = [
        (c1, stats.get("today_total",0),   "Today's Visitors",  "📅", "#E8601C", "today"),
        (c2, stats.get("currently_in",0),  "Currently Inside",  "🏃", "#22c55e", "inside"),
        (c3, stats.get("today_checkout",0),"Checked Out Today", "✅", "#60a5fa", "checkout"),
        (c4, stats.get("all_time",0),      "All-Time Total",    "📊", "#a78bfa", "alltime"),
        (c5, stats.get("pending_prereg",0),"Pending Pre-Reg",   "📅", "#fbbf24", "prereg"),
    ]
    # Cards as styled buttons — identical look to original dark design
    st.markdown("""
    <style>
    /* Each card IS the button — no separate element needed */
    .mc-o > button, .mc-g > button, .mc-b > button, .mc-p > button, .mc-y > button {
        width: 100% !important;
        height: 90px !important;
        border-radius: 10px !important;
        padding: 14px 18px !important;
        text-align: left !important;
        font-weight: 800 !important;
        line-height: 1.3 !important;
        transition: all 0.2s !important;
        box-shadow: 0 4px 12px rgba(0,0,0,0.4) !important;
    }
    .mc-o > button { background: linear-gradient(135deg,#0D1B35,#0a1525) !important; border: 1px solid #1e3a6e !important; border-top: 3px solid #E8601C !important; color: #E8601C !important; }
    .mc-o > button:hover { transform: translateY(-2px) !important; box-shadow: 0 6px 20px rgba(232,96,28,0.3) !important; border-color: #E8601C !important; }
    .mc-g > button { background: linear-gradient(135deg,#0D1B35,#0a1525) !important; border: 1px solid #1e3a6e !important; border-top: 3px solid #22c55e !important; color: #22c55e !important; }
    .mc-g > button:hover { transform: translateY(-2px) !important; box-shadow: 0 6px 20px rgba(34,197,94,0.3) !important; border-color: #22c55e !important; }
    .mc-b > button { background: linear-gradient(135deg,#0D1B35,#0a1525) !important; border: 1px solid #1e3a6e !important; border-top: 3px solid #60a5fa !important; color: #60a5fa !important; }
    .mc-b > button:hover { transform: translateY(-2px) !important; box-shadow: 0 6px 20px rgba(96,165,250,0.3) !important; border-color: #60a5fa !important; }
    .mc-p > button { background: linear-gradient(135deg,#0D1B35,#0a1525) !important; border: 1px solid #1e3a6e !important; border-top: 3px solid #a78bfa !important; color: #a78bfa !important; }
    .mc-p > button:hover { transform: translateY(-2px) !important; box-shadow: 0 6px 20px rgba(167,139,250,0.3) !important; border-color: #a78bfa !important; }
    .mc-y > button { background: linear-gradient(135deg,#0D1B35,#0a1525) !important; border: 1px solid #1e3a6e !important; border-top: 3px solid #fbbf24 !important; color: #fbbf24 !important; }
    .mc-y > button:hover { transform: translateY(-2px) !important; box-shadow: 0 6px 20px rgba(251,191,36,0.3) !important; border-color: #fbbf24 !important; }
    /* Selected card gets bright border */
    .mc-o-active > button { border: 2px solid #E8601C !important; border-top: 4px solid #E8601C !important; background: linear-gradient(135deg,#1a0a00,#2a1200) !important; }
    .mc-g-active > button { border: 2px solid #22c55e !important; border-top: 4px solid #22c55e !important; background: linear-gradient(135deg,#001a0a,#002a14) !important; }
    .mc-b-active > button { border: 2px solid #60a5fa !important; border-top: 4px solid #60a5fa !important; background: linear-gradient(135deg,#00101a,#001a2a) !important; }
    .mc-p-active > button { border: 2px solid #a78bfa !important; border-top: 4px solid #a78bfa !important; background: linear-gradient(135deg,#0e001a,#18002a) !important; }
    .mc-y-active > button { border: 2px solid #fbbf24 !important; border-top: 4px solid #fbbf24 !important; background: linear-gradient(135deg,#1a1200,#2a1e00) !important; }
    </style>
    """, unsafe_allow_html=True)

    card_data = [
        (c1, stats.get("today_total",0),   "📅", "TODAY'S VISITORS",  "#E8601C", "today"),
        (c2, stats.get("currently_in",0),  "🏃", "CURRENTLY INSIDE",  "#22c55e", "inside"),
        (c3, stats.get("today_checkout",0),"✅", "CHECKED OUT TODAY", "#60a5fa", "checkout"),
        (c4, stats.get("all_time",0),      "📊", "ALL-TIME TOTAL",    "#a78bfa", "alltime"),
        (c5, stats.get("pending_prereg",0),"📅", "PENDING PRE-REG",   "#fbbf24", "prereg"),
    ]

    for col, val, icon, label, color, key in card_data:
        with col:
            active = st.session_state.dash_view == key
            glow = f"box-shadow:0 0 0 3px {color},0 4px 20px rgba(0,0,0,0.4);" if active else "box-shadow:0 4px 12px rgba(0,0,0,0.3);"
            # Render the visual card — exact original design
            st.markdown(f"""
            <div style="background:linear-gradient(135deg,#0D1B35,#0a1525);
                        border:1px solid #1e3a6e;
                        border-top:4px solid {color};
                        border-radius:10px;
                        padding:16px 18px 10px 18px;
                        {glow}
                        margin-bottom:0px;">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;">
                <div style="font-size:36px;font-weight:900;
                            color:{color};font-family:monospace;
                            line-height:1;">{val}</div>
                <div style="font-size:22px;opacity:0.7;">{icon}</div>
              </div>
              <div style="font-size:11px;color:#b0c8f0;margin-top:8px;
                          text-transform:uppercase;letter-spacing:0.8px;
                          font-weight:600;">{label}</div>
            </div>""", unsafe_allow_html=True)
            if st.button("▲ Click card above to view details ▲" if st.session_state.dash_view == key else "▼ Click to view details", key=f"dash_btn_{key}", use_container_width=True):
                st.session_state.dash_view = key if not active else None
                st.rerun()

    # ── Detail panel based on which card was clicked ──
    if st.session_state.dash_view:
        view = st.session_state.dash_view
        st.markdown("---")

        if view == "today":
            st.markdown("### 📅 Today's Visitors — Full Details")
            rows = get_all_visitors(filter_date=today_str())
            if rows:
                df = pd.DataFrame([{
                    "Gate Pass": v["gate_pass"], "Name": v["name"],
                    "Mobile": v["contact"], "Host": v.get("host_name","—"),
                    "Department": v.get("department","—"),
                    "Purpose": v.get("visit_purpose","—"),
                    "Gate": v.get("gate","—"), "Shift": v.get("shift","—"),
                    "Check-In": str(v["checkin_time"])[:16],
                    "Status": v.get("status","—").upper(),
                } for v in rows])
                st.dataframe(df, use_container_width=True, hide_index=True)
                csv = df.to_csv(index=False).encode()
                st.download_button("📥 Download CSV", csv, f"today_visitors_{today_str()}.csv", "text/csv")
            else:
                st.info("No visitors today yet.")

        elif view == "inside":
            st.markdown("### 🏃 Currently Inside — Live List")
            rows = get_currently_inside()
            if rows:
                df = pd.DataFrame([{
                    "Gate Pass": v["gate_pass"], "Name": v["name"],
                    "Mobile": v["contact"], "Host": v.get("host_name","—"),
                    "Department": v.get("department","—"),
                    "Gate": v.get("gate","—"),
                    "Duration": format_duration(v["checkin_time"]),
                    "Overstay": "⚠️ YES" if is_overstay(v["checkin_time"]) else "✅ No",
                } for v in rows])
                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info("No visitors currently inside.")

        elif view == "checkout":
            st.markdown("### ✅ Checked Out Today")
            rows = get_all_visitors(filter_date=today_str(), status="checked_out")
            if rows:
                df = pd.DataFrame([{
                    "Gate Pass": v["gate_pass"], "Name": v["name"],
                    "Mobile": v["contact"], "Host": v.get("host_name","—"),
                    "Department": v.get("department","—"),
                    "Check-In": str(v["checkin_time"])[:16],
                    "Check-Out": str(v.get("checkout_time","—"))[:16],
                    "Duration": format_duration(v["checkin_time"], v.get("checkout_time")),
                } for v in rows])
                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info("No check-outs today yet.")

        elif view == "alltime":
            st.markdown("### 📊 All-Time Visitor Records")
            rows = get_all_visitors()
            if rows:
                df = pd.DataFrame([{
                    "Gate Pass": v["gate_pass"], "Name": v["name"],
                    "Mobile": v["contact"], "Host": v.get("host_name","—"),
                    "Department": v.get("department","—"),
                    "Gate": v.get("gate","—"),
                    "Date": str(v["checkin_time"])[:10],
                    "Status": v.get("status","—").upper(),
                } for v in rows])
                st.dataframe(df, use_container_width=True, hide_index=True)
                csv = df.to_csv(index=False).encode()
                st.download_button("📥 Download CSV", csv, f"all_visitors_{today_str()}.csv", "text/csv")
            else:
                st.info("No visitor records found.")

        elif view == "prereg":
            st.markdown("### 📅 Pending Pre-Registrations")
            rows = get_all_pre_registrations()
            pending = [r for r in rows if r.get("status") == "pending"]
            if pending:
                df = pd.DataFrame([{
                    "Name": r["visitor_name"], "Mobile": r["visitor_contact"],
                    "Host": r.get("host_name","—"), "Department": r.get("department","—"),
                    "Expected Date": str(r.get("expected_date","—")),
                    "Expected Time": r.get("expected_time","—"),
                    "Gate": r.get("gate","—"), "Purpose": r.get("visit_purpose","—"),
                } for r in pending])
                st.dataframe(df, use_container_width=True, hide_index=True)
            else:
                st.info("No pending pre-registrations.")

        st.markdown("---")

    st.markdown("<br>", unsafe_allow_html=True)

    # Charts row
    chart_c1, chart_c2 = st.columns(2)

    with chart_c1:
        st.markdown("**Last 7 Days — Daily Visitor Count**")
        daily = get_daily_counts(7)
        if daily:
            df = pd.DataFrame(daily)
            df["visit_date"] = pd.to_datetime(df["visit_date"])
            fig = px.bar(
                df, x="visit_date", y="total",
                color_discrete_sequence=["#E8601C"],
                labels={"visit_date": "Date", "total": "Visitors"},
            )
            fig.update_layout(
                paper_bgcolor="#0D1B35", plot_bgcolor="#0D1B35",
                font_color="#F0F2F6", margin=dict(t=10, b=10),
                xaxis=dict(gridcolor="#1e3a6e"), yaxis=dict(gridcolor="#1e3a6e"),
            )
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data for the last 7 days.")

    with chart_c2:
        st.markdown("**Gate-Wise Visitor Distribution**")
        gate_data = get_gate_breakdown()
        if gate_data:
            df_g = pd.DataFrame(gate_data)
            fig_g = px.pie(
                df_g, names="gate", values="total",
                color_discrete_sequence=px.colors.sequential.Blues_r,
                hole=0.4,
            )
            fig_g.update_layout(
                paper_bgcolor="#0D1B35", font_color="#F0F2F6",
                margin=dict(t=10, b=10),
                legend=dict(bgcolor="#0D1B35"),
            )
            st.plotly_chart(fig_g, use_container_width=True)
        else:
            st.info("No gate data available.")

    # Overstay Alerts
    st.markdown("""
    <div class="section-header">
      <h3>⚠️ Overstay Alerts</h3>
      <p>Visitors inside for more than 4 hours</p>
    </div>
    """, unsafe_allow_html=True)

    inside = get_currently_inside()
    overstay_list = [v for v in inside if is_overstay(v["checkin_time"])]

    if not overstay_list:
        st.success("✅ No overstay alerts. All visitors within permitted time.")
    else:
        for v in overstay_list:
            dur = format_duration(v["checkin_time"])
            st.markdown(f"""
            <div class="alert-red">
              ⚠️ <strong>{v['name']}</strong> ({v['contact']}) &nbsp;|&nbsp;
              Gate Pass: <code>{v['gate_pass']}</code> &nbsp;|&nbsp;
              Duration: <strong>{dur}</strong> &nbsp;|&nbsp;
              Host: {v.get('host_name','—')} &nbsp;|&nbsp; Gate: {v.get('gate','—')}
            </div>
            """, unsafe_allow_html=True)

    # Currently Inside table
    st.markdown("""
    <div class="section-header">
      <h3>🏃 Currently Inside</h3>
    </div>
    """, unsafe_allow_html=True)

    if inside:
        rows = []
        for v in inside:
            rows.append({
                "Gate Pass": v["gate_pass"],
                "Name": v["name"],
                "Mobile": v["contact"],
                "Host": v.get("host_name","—"),
                "Department": v.get("department","—"),
                "Gate": v.get("gate","—"),
                "Duration": format_duration(v["checkin_time"]),
                "Overstay": "⚠️ YES" if is_overstay(v["checkin_time"]) else "✅ No",
            })
        df_inside = pd.DataFrame(rows)
        st.dataframe(df_inside, use_container_width=True, hide_index=True)
    else:
        st.info("No visitors currently inside.")

    render_footer()


# ─────────────────────────────────────────────
# PAGE 7 — VISITOR LOG
# ─────────────────────────────────────────────

def page_visitorlog():
    require_role("receptionist")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>📋 Visitor Log</h3>
      <p>Complete visitor records with filters and export</p>
    </div>
    """, unsafe_allow_html=True)

    # Filters
    fc1, fc2, fc3, fc4, fc5 = st.columns(5)
    with fc1:
        filter_date = st.date_input("Date", value=datetime.now(IST).date(), key="vl_date")
    with fc2:
        filter_status = st.selectbox("Status", ["All", "checked_in", "checked_out"], key="vl_status")
    with fc3:
        filter_gate = st.selectbox("Gate", ["All"] + GATES, key="vl_gate")
    with fc4:
        filter_shift = st.selectbox("Shift", ["All", "Morning", "Evening", "Night"], key="vl_shift")
    with fc5:
        search = st.text_input("Search", placeholder="Name / Mobile / Gate Pass", key="vl_search")

    visitors = get_all_visitors(
        filter_date=str(filter_date),
        status=filter_status,
        search=search,
        gate=filter_gate if filter_gate != "All" else None,
        shift=filter_shift if filter_shift != "All" else None,
    )

    st.markdown(f"**{len(visitors)} record(s) found**")

    if visitors:
        rows = []
        for v in visitors:
            status = v.get("status","—")
            rows.append({
                "Gate Pass": v["gate_pass"],
                "Name": v["name"],
                "Mobile": v["contact"],
                "Host": v.get("host_name","—"),
                "Department": v.get("department","—"),
                "Purpose": v.get("visit_purpose","—"),
                "Gate": v.get("gate","—"),
                "Shift": v.get("shift","—"),
                "Check-In": str(v["checkin_time"])[:16],
                "Check-Out": str(v.get("checkout_time","—"))[:16] if v.get("checkout_time") else "—",
                "Duration": format_duration(v["checkin_time"], v.get("checkout_time")),
                "Status": status.upper(),
            })
        df_log = pd.DataFrame(rows)
        st.dataframe(df_log, use_container_width=True, hide_index=True)

        # CSV export
        csv_bytes = df_log.to_csv(index=False).encode("utf-8")
        st.download_button(
            "📥 Export to CSV",
            data=csv_bytes,
            file_name=f"BHEL_VisitorLog_{today_str()}.csv",
            mime="text/csv",
        )

    st.markdown("---")
    st.markdown("**View Visitor Detail by Gate Pass**")
    detail_gp = st.text_input("Enter Gate Pass", placeholder="BHEL-XXXXXX", key="vl_detail_gp")
    if st.button("🔍 View Detail", key="vl_detail_btn"):
        v = get_visitor_by_gate_pass(detail_gp.strip().upper())
        if not v:
            st.error("❌ Gate pass not found.")
        else:
            dc1, dc2 = st.columns([1, 3])
            with dc1:
                if v.get("photo"):
                    pil = decode_image(v["photo"])
                    if pil:
                        st.image(pil, width=140, caption="Visitor Photo")
            with dc2:
                status = v.get("status","—")
                sc = {"checked_in":"pin","checked_out":"pout"}.get(status,"pout")
                st.markdown(f"""
                <div class="gp-card">
                  <div class="gp-code">{v['gate_pass']}</div>
                  <div class="gp-row">
                    <div class="gp-field"><div class="gp-field-label">Name</div><div class="gp-field-value">{v['name']}</div></div>
                    <div class="gp-field"><div class="gp-field-label">Mobile</div><div class="gp-field-value">{v['contact']}</div></div>
                    <div class="gp-field"><div class="gp-field-label">Status</div><div class="gp-field-value"><span class="pill {sc}">{status.upper()}</span></div></div>
                    <div class="gp-field"><div class="gp-field-label">Host</div><div class="gp-field-value">{v.get('host_name','—')}</div></div>
                    <div class="gp-field"><div class="gp-field-label">Department</div><div class="gp-field-value">{v.get('department','—')}</div></div>
                    <div class="gp-field"><div class="gp-field-label">Purpose</div><div class="gp-field-value">{v.get('visit_purpose','—')}</div></div>
                    <div class="gp-field"><div class="gp-field-label">Gate</div><div class="gp-field-value">{v.get('gate','—')}</div></div>
                    <div class="gp-field"><div class="gp-field-label">Duration</div><div class="gp-field-value">{format_duration(v['checkin_time'],v.get('checkout_time'))}</div></div>
                  </div>
                </div>
                """, unsafe_allow_html=True)
                # Download badge
                pdf_bytes = generate_visitor_badge(v)
                st.download_button(
                    "🖨️ Download Badge",
                    data=pdf_bytes,
                    file_name=f"{v['gate_pass']}_Badge.pdf",
                    mime="application/pdf",
                )

    render_footer()


# ─────────────────────────────────────────────
# PAGE 8 — CURRENTLY INSIDE
# ─────────────────────────────────────────────

def page_currently_inside():
    require_role("receptionist")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>🏃 Currently Inside</h3>
      <p>All visitors currently on BHEL premises</p>
    </div>
    """, unsafe_allow_html=True)

    if st.button("🔄 Refresh", key="ci_refresh"):
        st.rerun()

    inside = get_currently_inside()
    overstay_count = sum(1 for v in inside if is_overstay(v["checkin_time"]))

    # 3 metric cards
    m1, m2, m3 = st.columns(3)
    with m1:
        st.markdown(f"""
        <div class="mc" style="--mc-color:#22c55e;">
          <span class="mc-icon">🏃</span>
          <div class="mc-value">{len(inside)}</div>
          <div class="mc-label">Currently Inside</div>
        </div>""", unsafe_allow_html=True)
    with m2:
        st.markdown(f"""
        <div class="mc" style="--mc-color:#f87171;">
          <span class="mc-icon">⚠️</span>
          <div class="mc-value">{overstay_count}</div>
          <div class="mc-label">Overstay Alerts</div>
        </div>""", unsafe_allow_html=True)
    with m3:
        normal = len(inside) - overstay_count
        st.markdown(f"""
        <div class="mc" style="--mc-color:#60a5fa;">
          <span class="mc-icon">✅</span>
          <div class="mc-value">{normal}</div>
          <div class="mc-label">Within Time Limit</div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Emergency Muster Report
    if inside:
        muster_rows = []
        for v in inside:
            muster_rows.append({
                "Gate Pass": v["gate_pass"],
                "Name": v["name"],
                "Mobile": v["contact"],
                "Host": v.get("host_name","—"),
                "Department": v.get("department","—"),
                "Gate": v.get("gate","—"),
                "Check-In": str(v["checkin_time"])[:16],
                "Duration": format_duration(v["checkin_time"]),
                "Vehicle": v.get("vehicle_number","—"),
                "Overstay": "YES" if is_overstay(v["checkin_time"]) else "No",
            })
        df_muster = pd.DataFrame(muster_rows)
        csv_muster = df_muster.to_csv(index=False).encode("utf-8")
        st.download_button(
            "🚨 Download Emergency Muster Report (CSV)",
            data=csv_muster,
            file_name=f"BHEL_Muster_{today_str()}.csv",
            mime="text/csv",
            help="Emergency evacuation list — share with security team",
        )

    # Expandable visitor cards
    if not inside:
        st.info("✅ No visitors currently inside BHEL premises.")
    else:
        for v in inside:
            overstay = is_overstay(v["checkin_time"])
            dur = format_duration(v["checkin_time"])
            card_class = "visitor-card-overstay" if overstay else ""

            with st.expander(
                f"{'⚠️' if overstay else '✅'} {v['name']} — {v.get('department','—')} | {dur}",
                expanded=overstay,
            ):
                col_ph, col_det = st.columns([1, 4])
                with col_ph:
                    if v.get("photo"):
                        pil = decode_image(v["photo"])
                        if pil:
                            st.image(pil, width=110)
                with col_det:
                    st.markdown(f"""
                    <div class="visitor-card {card_class}">
                      <strong style="color:#ffffff;font-size:16px;">{v['name']}</strong>
                      &nbsp;<span class="pill pin">INSIDE</span>
                      {'&nbsp;<span class="pill pov">⚠️ OVERSTAY</span>' if overstay else ''}
                      <br><br>
                      <span style="color:#7a9cc0;">Gate Pass:</span> <code style="color:#FFD700;">{v['gate_pass']}</code> &nbsp;|&nbsp;
                      <span style="color:#7a9cc0;">Mobile:</span> {v['contact']}<br>
                      <span style="color:#7a9cc0;">Host:</span> {v.get('host_name','—')} &nbsp;|&nbsp;
                      <span style="color:#7a9cc0;">Dept:</span> {v.get('department','—')}<br>
                      <span style="color:#7a9cc0;">Purpose:</span> {v.get('visit_purpose','—')} &nbsp;|&nbsp;
                      <span style="color:#7a9cc0;">Gate:</span> {v.get('gate','—')}<br>
                      <span style="color:#7a9cc0;">Duration:</span> <strong style="color:{'#f87171' if overstay else '#4ade80'};">{dur}</strong>
                    </div>
                    """, unsafe_allow_html=True)

    render_footer()


# ─────────────────────────────────────────────
# PAGE 9 — BLACKLIST
# ─────────────────────────────────────────────

def page_blacklist():
    require_role("supervisor")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>🚫 Blacklist Management</h3>
      <p>Blocked contacts are auto-denied at check-in</p>
    </div>
    """, unsafe_allow_html=True)

    tab_add, tab_view = st.tabs(["➕ Add to Blacklist", "📋 View Blacklist"])

    with tab_add:
        with st.form("blacklist_form", clear_on_submit=True):
            bl_contact = st.text_input("Mobile Number *", placeholder="10-digit mobile number", max_chars=10)
            bl_name = st.text_input("Name (optional)", placeholder="Visitor's name")
            bl_reason = st.text_area("Reason for Blacklisting *", placeholder="Explain why this contact is being blocked...")
            bl_submitted = st.form_submit_button("🚫 Add to Blacklist", use_container_width=True)

        if bl_submitted:
            if not is_valid_indian_mobile(bl_contact):
                st.error("❌ Valid 10-digit mobile number required.")
            elif not bl_reason.strip():
                st.error("❌ Reason is required.")
            else:
                ok = add_to_blacklist(
                    contact=bl_contact.strip(),
                    name=bl_name.strip(),
                    reason=bl_reason.strip(),
                    added_by=st.session_state.get("username","supervisor"),
                )
                if ok:
                    st.success(f"✅ **{bl_contact}** added to blacklist.")
                    add_audit_log("BLACKLIST_ADD", f"Added {bl_contact} ({bl_name}) to blacklist. Reason: {bl_reason}", st.session_state.get("username","supervisor"))
                else:
                    st.error("❌ Failed to add. May already be blacklisted.")

    with tab_view:
        if st.button("🔄 Refresh", key="bl_refresh"):
            st.rerun()

        bl_list = get_blacklist()
        if not bl_list:
            st.info("Blacklist is empty.")
        else:
            st.markdown(f"**{len(bl_list)} blocked contact(s)**")
            for bl in bl_list:
                with st.expander(f"🚫 {bl['contact']} — {bl.get('name','Unknown')}"):
                    st.write(f"**Reason:** {bl.get('reason','—')}")
                    st.write(f"**Added on:** {str(bl.get('added_on','—'))[:16]}")
                    st.write(f"**Added by:** {bl.get('added_by','—')}")
                    if st.button(f"✅ Remove from Blacklist", key=f"bl_rm_{bl['contact']}"):
                        ok = remove_from_blacklist(bl["contact"])
                        if ok:
                            add_audit_log("BLACKLIST_REMOVE", f"Removed {bl['contact']} from blacklist", st.session_state.get("username","supervisor"))
                            st.success("Removed.")
                            st.rerun()
                        else:
                            st.error("Failed to remove.")

    render_footer()


# ─────────────────────────────────────────────
# PAGE 10 — ANALYTICS
# ─────────────────────────────────────────────

def page_analytics():
    require_role("manager")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>📈 Analytics Dashboard</h3>
      <p>Insights into BHEL visitor patterns</p>
    </div>
    """, unsafe_allow_html=True)

    period = st.selectbox("Analysis Period", [7, 30, 90], format_func=lambda x: f"Last {x} Days", key="analytics_period")

    CHART_LAYOUT = dict(
        paper_bgcolor="#0D1B35",
        plot_bgcolor="#0D1B35",
        font_color="#F0F2F6",
        margin=dict(t=30, b=30, l=20, r=20),
        xaxis=dict(gridcolor="#1e3a6e"),
        yaxis=dict(gridcolor="#1e3a6e"),
    )

    # Row 1: Daily trend + Hourly distribution
    r1c1, r1c2 = st.columns(2)

    with r1c1:
        st.markdown("**Daily Visitor Trend**")
        daily = get_daily_counts(period)
        if daily:
            df = pd.DataFrame(daily)
            df["visit_date"] = pd.to_datetime(df["visit_date"])
            fig = px.area(df, x="visit_date", y="total",
                          color_discrete_sequence=["#E8601C"],
                          labels={"visit_date":"Date","total":"Visitors"})
            fig.update_traces(fill="tozeroy", fillcolor="rgba(232,96,28,0.15)")
            fig.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("No data available.")

    with r1c2:
        st.markdown("**Busiest Hours of Day**")
        hourly = get_hourly_distribution()
        if hourly:
            df_h = pd.DataFrame(hourly)
            df_h["hour_label"] = df_h["hour"].apply(lambda x: f"{x:02d}:00")
            fig_h = px.bar(df_h, x="hour_label", y="total",
                           color_discrete_sequence=["#003087"],
                           labels={"hour_label":"Hour (IST)","total":"Visitors"})
            fig_h.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig_h, use_container_width=True)
        else:
            st.info("No data available.")

    # Row 2: Purpose + Department
    r2c1, r2c2 = st.columns(2)

    with r2c1:
        st.markdown("**Purpose Breakdown**")
        purpose = get_purpose_breakdown()
        if purpose:
            df_p = pd.DataFrame(purpose)
            fig_p = px.bar(df_p, x="total", y="visit_purpose", orientation="h",
                           color_discrete_sequence=["#E8601C"],
                           labels={"total":"Count","visit_purpose":"Purpose"})
            fig_p.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig_p, use_container_width=True)
        else:
            st.info("No data available.")

    with r2c2:
        st.markdown("**Department Breakdown**")
        dept = get_dept_breakdown()
        if dept:
            df_d = pd.DataFrame(dept)
            fig_d = px.bar(df_d, x="total", y="department", orientation="h",
                           color_discrete_sequence=["#004080"],
                           labels={"total":"Visitors","department":"Department"})
            fig_d.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig_d, use_container_width=True)
        else:
            st.info("No data available.")

    # Row 3: Gate pie + Shift bar + Top hosts
    r3c1, r3c2, r3c3 = st.columns(3)

    with r3c1:
        st.markdown("**Gate-Wise Distribution**")
        gates = get_gate_breakdown()
        if gates:
            df_g = pd.DataFrame(gates)
            fig_g = px.pie(df_g, names="gate", values="total",
                           color_discrete_sequence=px.colors.sequential.Blues_r,
                           hole=0.4)
            fig_g.update_layout(paper_bgcolor="#0D1B35", font_color="#F0F2F6",
                                 margin=dict(t=10,b=10), legend=dict(bgcolor="#0D1B35"))
            st.plotly_chart(fig_g, use_container_width=True)
        else:
            st.info("No data.")

    with r3c2:
        st.markdown("**Shift-Wise Distribution**")
        shifts = get_shift_breakdown()
        if shifts:
            df_s = pd.DataFrame(shifts)
            colors_map = {"Morning":"#FF9933","Evening":"#003087","Night":"#138808"}
            df_s["color"] = df_s["shift"].map(lambda x: colors_map.get(x,"#E8601C"))
            fig_s = px.bar(df_s, x="shift", y="total",
                           color="shift",
                           color_discrete_map=colors_map,
                           labels={"shift":"Shift","total":"Visitors"})
            fig_s.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig_s, use_container_width=True)
        else:
            st.info("No data.")

    with r3c3:
        st.markdown("**Top 10 Hosts**")
        hosts = get_top_hosts(10)
        if hosts:
            df_hosts = pd.DataFrame(hosts)
            fig_hosts = px.bar(df_hosts, x="total", y="host_name", orientation="h",
                               color_discrete_sequence=["#FFD700"],
                               labels={"total":"Visitors","host_name":"Host"})
            fig_hosts.update_layout(**CHART_LAYOUT)
            st.plotly_chart(fig_hosts, use_container_width=True)
        else:
            st.info("No data.")

    render_footer()


# ─────────────────────────────────────────────
# PAGE 11 — AUDIT LOG
# ─────────────────────────────────────────────

def page_auditlog():
    require_role("supervisor")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>🗒️ Audit Log</h3>
      <p>All system events and actions</p>
    </div>
    """, unsafe_allow_html=True)

    search_audit = st.text_input("Search audit log", placeholder="Action / User / Details", key="audit_search")

    logs = get_audit_log(limit=300)

    if search_audit:
        q = search_audit.lower()
        logs = [l for l in logs if q in str(l.get("action","")).lower()
                or q in str(l.get("details","")).lower()
                or q in str(l.get("performed_by","")).lower()]

    st.markdown(f"**{len(logs)} event(s)**")

    if logs:
        rows = [{
            "Timestamp": str(l.get("timestamp",""))[:16],
            "Action": l.get("action","—"),
            "Details": str(l.get("details",""))[:80],
            "Performed By": l.get("performed_by","system"),
        } for l in logs]
        df_audit = pd.DataFrame(rows)
        st.dataframe(df_audit, use_container_width=True, hide_index=True)

        csv_audit = df_audit.to_csv(index=False).encode("utf-8")
        st.download_button(
            "📥 Export Audit Log (CSV)",
            data=csv_audit,
            file_name=f"BHEL_AuditLog_{today_str()}.csv",
            mime="text/csv",
        )
    else:
        st.info("No audit log entries found.")

    render_footer()


# ─────────────────────────────────────────────
# PAGE 12 — SETTINGS
# ─────────────────────────────────────────────

def page_settings():
    require_role("manager")
    render_header()
    st.markdown("""
    <div class="section-header">
      <h3>⚙️ Settings</h3>
      <p>System configuration and maintenance</p>
    </div>
    """, unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs(["🗂️ Data Retention", "📧 Email Test", "📱 SMS Test", "ℹ️ System Info"])

    with tab1:
        st.markdown("**Data Retention Policy**")
        retention_days = st.slider(
            "Delete visitor records older than (days)",
            min_value=30, max_value=365, value=90, step=10,
        )
        st.warning(f"⚠️ This will permanently delete all visitor records older than **{retention_days} days**.")
        col_btn, _ = st.columns([1, 3])
        with col_btn:
            if st.button("🗑️ Run Cleanup", key="cleanup_btn"):
                deleted = delete_old_records(retention_days)
                if deleted > 0:
                    st.success(f"✅ Deleted **{deleted}** records older than {retention_days} days.")
                    add_audit_log("DATA_CLEANUP", f"Deleted {deleted} records older than {retention_days} days", st.session_state.get("username","manager"))
                else:
                    st.info("No records found older than the specified period.")

    with tab2:
        st.markdown("**Test Email Configuration**")
        test_email_addr = st.text_input("Send test email to:", placeholder="your@email.com", key="test_email_input")
        if st.button("📧 Send Test Email", key="send_test_email"):
            if not test_email_addr.strip():
                st.error("Enter a recipient email address.")
            else:
                ok, msg = send_test_email(test_email_addr.strip())
                if ok:
                    st.success(f"✅ {msg}")
                else:
                    st.error(f"❌ {msg}")

        with st.expander("📖 Gmail SMTP Setup Guide"):
            st.markdown("""
            1. Go to your Google Account → **Security** → enable **2-Step Verification**
            2. Search for **App Passwords** → Create one for "Mail" + "Other (VisitLog)"
            3. Copy the 16-character App Password
            4. In `secrets.toml`, set:
               ```
               EMAIL_ENABLED = "true"
               EMAIL_SENDER = "your.email@gmail.com"
               EMAIL_PASSWORD = "xxxx xxxx xxxx xxxx"
               ```
            5. Use the **Send Test Email** button above to verify.
            """)

    with tab3:
        st.markdown("**Test SMS Configuration**")
        test_sms_num = st.text_input("Send test SMS to:", placeholder="10-digit mobile", key="test_sms_input", max_chars=10)
        if st.button("📱 Send Test SMS", key="send_test_sms"):
            if not is_valid_indian_mobile(test_sms_num):
                st.error("Enter a valid 10-digit Indian mobile number.")
            else:
                from notifications import send_visitor_sms
                ok, msg = send_visitor_sms(test_sms_num, {
                    "name": "Test Visitor",
                    "gate_pass": "BHEL-TEST1",
                    "host_name": "Test Host",
                    "gate": "Gate 1",
                })
                if ok:
                    st.success(f"✅ {msg}")
                else:
                    st.error(f"❌ {msg}")

        with st.expander("📖 Fast2SMS Setup Guide"):
            st.markdown("""
            1. Create account at **fast2sms.com**
            2. Go to **Dev API** → copy your API key
            3. In `secrets.toml`, set:
               ```
               SMS_ENABLED = "true"
               FAST2SMS_KEY = "your_api_key_here"
               ```
            """)

    with tab4:
        st.markdown("**System Information**")
        import platform, sys
        info = {
            "Application": "VisitLog — BHEL Visitor Management System",
            "Version": "1.0.0",
            "Python": sys.version.split()[0],
            "Platform": platform.system() + " " + platform.release(),
            "Streamlit": st.__version__,
            "Database": "Supabase (PostgreSQL via psycopg2)",
            "BHEL Unit": _safe_secret("BHEL_UNIT", "Not configured"),
            "City": _safe_secret("BHEL_CITY", "Not configured"),
            "Email Enabled": _safe_secret("EMAIL_ENABLED", "false"),
            "SMS Enabled": _safe_secret("SMS_ENABLED", "false"),
            "Current Shift": get_current_shift(),
            "Server Time (IST)": now_str(),
        }
        df_info = pd.DataFrame(list(info.items()), columns=["Parameter", "Value"])
        st.dataframe(df_info, use_container_width=True, hide_index=True)

        with st.expander("🚀 Deployment Guide — Streamlit Cloud"):
            st.markdown("""
            ### Deploy VisitLog to Streamlit Cloud

            **Step 1 — Push to GitHub**
            ```bash
            git init
            git add .
            # Verify .gitignore excludes secrets.toml
            git commit -m "Initial commit — VisitLog BHEL"
            git remote add origin https://github.com/YOUR_USERNAME/bhel-visitlog.git
            git push -u origin main
            ```

            **Step 2 — Deploy on Streamlit Cloud**
            1. Go to [share.streamlit.io](https://share.streamlit.io)
            2. Sign in with GitHub
            3. Click **New app** → select `bhel-visitlog` repo → main file: `app.py`
            4. Set custom URL: `bhel-visitlog`
            5. **Advanced settings** → paste full `secrets.toml` content
            6. Click **Deploy**

            **Step 3 — Set up Supabase**
            1. Create project at [supabase.com](https://supabase.com)
            2. Region: South Asia (Mumbai)
            3. Settings → Database → Connection String → URI tab
            4. Paste as `DATABASE_URL` in secrets

            Live at: **bhel-visitlog.streamlit.app** 🚀
            """)

    render_footer()


# ─────────────────────────────────────────────
# MAIN ROUTER
# ─────────────────────────────────────────────

def main():
    inject_css()
    init_session_state()

    # Initialize DB on first load
    if "db_init" not in st.session_state:
        try:
            init_db()
            st.session_state.db_init = True
        except Exception as e:
            st.error(f"⚠️ Database connection failed: {e}\n\nPlease check your `DATABASE_URL` in `.streamlit/secrets.toml`.")
            st.stop()

    render_sidebar()

    page = st.session_state.get("page", "home")

    page_map = {
        "home": page_home,
        "checkin": page_checkin,
        "checkout": page_checkout,
        "preregister": page_preregister,
        "login": page_login,
        "dashboard": page_dashboard,
        "visitorlog": page_visitorlog,
        "inside": page_currently_inside,
        "blacklist": page_blacklist,
        "analytics": page_analytics,
        "auditlog": page_auditlog,
        "settings": page_settings,
    }

    page_fn = page_map.get(page, page_home)
    page_fn()


if __name__ == "__main__":
    main()