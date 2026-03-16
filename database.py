"""
database.py — VisitLog Database Layer
Supabase PostgreSQL via psycopg2
Visitor Management System for BHEL
"""

import streamlit as st
import psycopg2
import psycopg2.extras
from datetime import date, datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from utils import today_str, now_ist

IST = timezone(timedelta(hours=5, minutes=30))

# ─────────────────────────────────────────────
# CONNECTION
# ─────────────────────────────────────────────

@st.cache_resource
def get_connection():
    """Return a persistent psycopg2 connection to Supabase PostgreSQL."""
    db_url = st.secrets["DATABASE_URL"]
    conn = psycopg2.connect(db_url, cursor_factory=psycopg2.extras.RealDictCursor)
    conn.autocommit = True
    return conn


def _exec(sql: str, params=None, fetch: str = "none"):
    """
    Execute SQL with optional fetch.
    fetch: 'none' | 'one' | 'all'
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if fetch == "all":
                return cur.fetchall()
            elif fetch == "one":
                return cur.fetchone()
    except psycopg2.OperationalError:
        # Reconnect on stale connection
        get_connection.clear()
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if fetch == "all":
                return cur.fetchall()
            elif fetch == "one":
                return cur.fetchone()


# ─────────────────────────────────────────────
# DATABASE INITIALISATION
# ─────────────────────────────────────────────

def init_db():
    """Create all 4 tables if they don't exist."""

    # visitors table
    _exec("""
        CREATE TABLE IF NOT EXISTS visitors (
            id               SERIAL PRIMARY KEY,
            name             TEXT NOT NULL,
            contact          TEXT NOT NULL,
            host_name        TEXT,
            host_email       TEXT,
            department       TEXT,
            visit_purpose    TEXT,
            gate             TEXT,
            shift            TEXT,
            checkin_time     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            checkout_time    TIMESTAMPTZ,
            gate_pass        TEXT UNIQUE NOT NULL,
            photo            TEXT,
            id_proof         TEXT,
            vehicle_number   TEXT,
            vehicle_type     TEXT,
            visitor_type     TEXT,
            status           TEXT NOT NULL DEFAULT 'checked_in',
            notes            TEXT,
            checked_in_by    TEXT DEFAULT 'system'
        );
    """)

    # pre_registrations table
    _exec("""
        CREATE TABLE IF NOT EXISTS pre_registrations (
            id               SERIAL PRIMARY KEY,
            visitor_name     TEXT NOT NULL,
            visitor_contact  TEXT NOT NULL,
            host_name        TEXT,
            host_email       TEXT,
            department       TEXT,
            visit_purpose    TEXT,
            expected_date    DATE NOT NULL,
            expected_time    TEXT,
            gate             TEXT,
            notes            TEXT,
            status           TEXT NOT NULL DEFAULT 'pending',
            created_at       TIMESTAMPTZ DEFAULT NOW(),
            created_by       TEXT DEFAULT 'system'
        );
    """)

    # blacklist table
    _exec("""
        CREATE TABLE IF NOT EXISTS blacklist (
            id        SERIAL PRIMARY KEY,
            contact   TEXT UNIQUE NOT NULL,
            name      TEXT,
            reason    TEXT,
            added_on  TIMESTAMPTZ DEFAULT NOW(),
            added_by  TEXT DEFAULT 'system'
        );
    """)

    # audit_log table
    _exec("""
        CREATE TABLE IF NOT EXISTS audit_log (
            id            SERIAL PRIMARY KEY,
            action        TEXT NOT NULL,
            details       TEXT,
            performed_by  TEXT DEFAULT 'system',
            timestamp     TIMESTAMPTZ DEFAULT NOW()
        );
    """)


# ─────────────────────────────────────────────
# VISITORS — WRITE
# ─────────────────────────────────────────────

def add_visitor(
    name: str,
    contact: str,
    host_name: str,
    host_email: str,
    department: str,
    visit_purpose: str,
    gate: str,
    shift: str,
    gate_pass: str,
    photo: str = "",
    id_proof: str = "",
    vehicle_number: str = "",
    vehicle_type: str = "",
    visitor_type: str = "Individual",
    notes: str = "",
    checked_in_by: str = "system",
) -> bool:
    """Insert a new visitor record. Returns True on success."""
    try:
        _exec(
            """
            INSERT INTO visitors
                (name, contact, host_name, host_email, department, visit_purpose,
                 gate, shift, gate_pass, photo, id_proof, vehicle_number,
                 vehicle_type, visitor_type, status, notes, checked_in_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'checked_in',%s,%s)
            """,
            (
                name, contact, host_name, host_email, department, visit_purpose,
                gate, shift, gate_pass, photo, id_proof, vehicle_number,
                vehicle_type, visitor_type, notes, checked_in_by,
            ),
        )
        return True
    except Exception as e:
        st.error(f"DB add_visitor error: {e}")
        return False


def checkout_visitor(gate_pass: str, checkout_time=None) -> bool:
    """Mark a visitor as checked out. Returns True if a row was updated."""
    if checkout_time is None:
        checkout_time = datetime.now(IST)
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE visitors
                SET status='checked_out', checkout_time=%s
                WHERE gate_pass=%s AND status='checked_in'
                """,
                (checkout_time, gate_pass),
            )
            return cur.rowcount > 0
    except Exception as e:
        st.error(f"DB checkout_visitor error: {e}")
        return False


# ─────────────────────────────────────────────
# VISITORS — READ
# ─────────────────────────────────────────────

def get_visitor_by_gate_pass(gate_pass: str) -> Optional[Dict]:
    """Return visitor dict for a given gate pass."""
    row = _exec(
        "SELECT * FROM visitors WHERE gate_pass=%s LIMIT 1",
        (gate_pass,),
        fetch="one",
    )
    return dict(row) if row else None


def get_visitor_by_contact(contact: str) -> Optional[Dict]:
    """Return most recent visitor record for a contact number."""
    row = _exec(
        """
        SELECT * FROM visitors
        WHERE contact=%s
        ORDER BY checkin_time DESC
        LIMIT 1
        """,
        (contact,),
        fetch="one",
    )
    return dict(row) if row else None


def get_all_visitors(
    filter_date: str = None,
    status: str = None,
    search: str = None,
    gate: str = None,
    shift: str = None,
    dept: str = None,
) -> List[Dict]:
    """
    Return filtered visitor records.
    All params optional; None = no filter.
    """
    conditions = []
    params = []

    if filter_date:
        conditions.append("DATE(checkin_time AT TIME ZONE 'Asia/Kolkata') = %s")
        params.append(filter_date)

    if status and status != "All":
        conditions.append("status = %s")
        params.append(status)

    if search:
        conditions.append(
            "(name ILIKE %s OR contact ILIKE %s OR gate_pass ILIKE %s OR host_name ILIKE %s)"
        )
        like = f"%{search}%"
        params.extend([like, like, like, like])

    if gate and gate != "All":
        conditions.append("gate = %s")
        params.append(gate)

    if shift and shift != "All":
        conditions.append("shift = %s")
        params.append(shift)

    if dept and dept != "All":
        conditions.append("department = %s")
        params.append(dept)

    where_clause = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    sql = f"""
        SELECT * FROM visitors
        {where_clause}
        ORDER BY checkin_time DESC
        LIMIT 500
    """
    rows = _exec(sql, params if params else None, fetch="all")
    return [dict(r) for r in rows] if rows else []


def get_currently_inside() -> List[Dict]:
    """Return all visitors currently checked in."""
    rows = _exec(
        "SELECT * FROM visitors WHERE status='checked_in' ORDER BY checkin_time DESC",
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_stats() -> Dict[str, int]:
    """
    Return a stats dictionary:
    today_total, currently_in, today_checkout, all_time, pending_prereg
    """
    today = today_str()
    stats = {}

    row = _exec(
        "SELECT COUNT(*) AS c FROM visitors WHERE DATE(checkin_time AT TIME ZONE 'Asia/Kolkata')=%s",
        (today,),
        fetch="one",
    )
    stats["today_total"] = int(row["c"]) if row else 0

    row = _exec(
        "SELECT COUNT(*) AS c FROM visitors WHERE status='checked_in'",
        fetch="one",
    )
    stats["currently_in"] = int(row["c"]) if row else 0

    row = _exec(
        """
        SELECT COUNT(*) AS c FROM visitors
        WHERE status='checked_out'
          AND DATE(checkout_time AT TIME ZONE 'Asia/Kolkata')=%s
        """,
        (today,),
        fetch="one",
    )
    stats["today_checkout"] = int(row["c"]) if row else 0

    row = _exec("SELECT COUNT(*) AS c FROM visitors", fetch="one")
    stats["all_time"] = int(row["c"]) if row else 0

    row = _exec(
        "SELECT COUNT(*) AS c FROM pre_registrations WHERE status='pending' AND expected_date >= %s",
        (today,),
        fetch="one",
    )
    stats["pending_prereg"] = int(row["c"]) if row else 0

    return stats


# ─────────────────────────────────────────────
# ANALYTICS QUERIES
# ─────────────────────────────────────────────

def get_daily_counts(days: int = 7) -> List[Dict]:
    """Return daily visitor count for past N days."""
    rows = _exec(
        """
        SELECT DATE(checkin_time AT TIME ZONE 'Asia/Kolkata') AS visit_date,
               COUNT(*) AS total
        FROM visitors
        WHERE checkin_time >= NOW() - (%s || ' days')::INTERVAL
        GROUP BY visit_date
        ORDER BY visit_date ASC
        """,
        (str(days),),
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_hourly_distribution() -> List[Dict]:
    """Return visitor count grouped by hour of day (IST)."""
    rows = _exec(
        """
        SELECT EXTRACT(HOUR FROM checkin_time AT TIME ZONE 'Asia/Kolkata')::INT AS hour,
               COUNT(*) AS total
        FROM visitors
        GROUP BY hour
        ORDER BY hour ASC
        """,
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_purpose_breakdown() -> List[Dict]:
    rows = _exec(
        """
        SELECT visit_purpose, COUNT(*) AS total
        FROM visitors
        GROUP BY visit_purpose
        ORDER BY total DESC
        """,
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_gate_breakdown() -> List[Dict]:
    rows = _exec(
        """
        SELECT gate, COUNT(*) AS total
        FROM visitors
        GROUP BY gate
        ORDER BY total DESC
        """,
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_dept_breakdown() -> List[Dict]:
    rows = _exec(
        """
        SELECT department, COUNT(*) AS total
        FROM visitors
        GROUP BY department
        ORDER BY total DESC
        """,
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_shift_breakdown() -> List[Dict]:
    rows = _exec(
        """
        SELECT shift, COUNT(*) AS total
        FROM visitors
        GROUP BY shift
        ORDER BY total DESC
        """,
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


def get_top_hosts(limit: int = 10) -> List[Dict]:
    rows = _exec(
        """
        SELECT host_name, department, COUNT(*) AS total
        FROM visitors
        GROUP BY host_name, department
        ORDER BY total DESC
        LIMIT %s
        """,
        (limit,),
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


# ─────────────────────────────────────────────
# PRE-REGISTRATIONS
# ─────────────────────────────────────────────

def add_pre_registration(
    visitor_name: str,
    visitor_contact: str,
    host_name: str,
    host_email: str,
    department: str,
    visit_purpose: str,
    expected_date: str,
    expected_time: str,
    gate: str,
    notes: str = "",
    created_by: str = "system",
) -> bool:
    try:
        _exec(
            """
            INSERT INTO pre_registrations
                (visitor_name, visitor_contact, host_name, host_email,
                 department, visit_purpose, expected_date, expected_time,
                 gate, notes, status, created_by)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'pending',%s)
            """,
            (
                visitor_name, visitor_contact, host_name, host_email,
                department, visit_purpose, expected_date, expected_time,
                gate, notes, created_by,
            ),
        )
        return True
    except Exception as e:
        st.error(f"DB add_pre_registration error: {e}")
        return False


def get_pre_registration_by_contact(contact: str) -> Optional[Dict]:
    row = _exec(
        """
        SELECT * FROM pre_registrations
        WHERE visitor_contact=%s AND status='pending'
        ORDER BY expected_date ASC
        LIMIT 1
        """,
        (contact,),
        fetch="one",
    )
    return dict(row) if row else None


def get_all_pre_registrations(filter_date: str = None) -> List[Dict]:
    if filter_date:
        rows = _exec(
            "SELECT * FROM pre_registrations WHERE expected_date=%s ORDER BY expected_time ASC",
            (filter_date,),
            fetch="all",
        )
    else:
        rows = _exec(
            "SELECT * FROM pre_registrations ORDER BY expected_date DESC, expected_time ASC LIMIT 200",
            fetch="all",
        )
    return [dict(r) for r in rows] if rows else []


def mark_pre_registration_arrived(contact: str) -> bool:
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE pre_registrations
                SET status='arrived'
                WHERE visitor_contact=%s AND status='pending'
                """,
                (contact,),
            )
            return cur.rowcount > 0
    except Exception:
        return False


def expire_old_pre_registrations() -> int:
    """Mark past-date pending pre-registrations as expired."""
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE pre_registrations
                SET status='expired'
                WHERE status='pending' AND expected_date < %s
                """,
                (today_str(),),
            )
            return cur.rowcount
    except Exception:
        return 0


# ─────────────────────────────────────────────
# BLACKLIST
# ─────────────────────────────────────────────

def is_blacklisted(contact: str) -> bool:
    row = _exec(
        "SELECT id FROM blacklist WHERE contact=%s LIMIT 1",
        (contact,),
        fetch="one",
    )
    return row is not None


def add_to_blacklist(contact: str, name: str = "", reason: str = "", added_by: str = "system") -> bool:
    try:
        _exec(
            "INSERT INTO blacklist (contact, name, reason, added_by) VALUES (%s,%s,%s,%s) ON CONFLICT (contact) DO NOTHING",
            (contact, name, reason, added_by),
        )
        return True
    except Exception as e:
        st.error(f"DB add_to_blacklist error: {e}")
        return False


def remove_from_blacklist(contact: str) -> bool:
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute("DELETE FROM blacklist WHERE contact=%s", (contact,))
            return cur.rowcount > 0
    except Exception:
        return False


def get_blacklist() -> List[Dict]:
    rows = _exec(
        "SELECT * FROM blacklist ORDER BY added_on DESC",
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


# ─────────────────────────────────────────────
# AUDIT LOG
# ─────────────────────────────────────────────

def add_audit_log(action: str, details: str = "", performed_by: str = "system"):
    try:
        _exec(
            "INSERT INTO audit_log (action, details, performed_by) VALUES (%s,%s,%s)",
            (action, details, performed_by),
        )
    except Exception:
        pass  # Audit log failures are non-fatal


def get_audit_log(limit: int = 200) -> List[Dict]:
    rows = _exec(
        "SELECT * FROM audit_log ORDER BY timestamp DESC LIMIT %s",
        (limit,),
        fetch="all",
    )
    return [dict(r) for r in rows] if rows else []


# ─────────────────────────────────────────────
# DATA RETENTION
# ─────────────────────────────────────────────

def delete_old_records(days: int) -> int:
    """
    Delete visitor records older than N days.
    Returns count of deleted rows.
    """
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                DELETE FROM visitors
                WHERE checkin_time < NOW() - (%s || ' days')::INTERVAL
                RETURNING id
                """,
                (str(days),),
            )
            deleted = cur.rowcount
            return deleted
    except Exception as e:
        st.error(f"DB delete_old_records error: {e}")
        return 0
