"""
Data layer for the WNTR Returns app.

Reads config from Streamlit secrets when running on Streamlit Community Cloud,
and falls back to environment variables. With no Airtable token it keeps
everything in memory so the app can be clicked through without any setup.
"""

import os
import datetime as dt

import requests


def cfg(key, default=""):
    """Streamlit secrets first, then environment. Never hard-code the token."""
    try:
        import streamlit as st
        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return os.environ.get(key, default).strip()


BASE_ID = cfg("AIRTABLE_BASE_ID", "appGVoDj4X5NNUF2d")
TABLE = cfg("AIRTABLE_TABLE", "Cases")
TOKEN = cfg("AIRTABLE_TOKEN")

LIVE = bool(TOKEN)
API = f"https://api.airtable.com/v0/{BASE_ID}/{TABLE}"
IST = dt.timezone(dt.timedelta(hours=5, minutes=30))

# ---------------------------------------------------------------------------
# Stages
# ---------------------------------------------------------------------------
RETURN_REQUESTED = "1. Return requested"
RETURN_RECEIVED = "2. Received at warehouse"
RETURN_REFUNDED = "3. Refund disbursed"

EX_REQUESTED = "1. Exchange requested"
EX_PICKED_UP = "2. Picked up"
EX_DISBURSED = "3. Exchange disbursed"
EX_RECEIVED = "4. Exchange received back"

CLOSED = "Closed"
CLOSED_QC_FAIL = "Closed - QC failed"

DONE_STAGES = {RETURN_REFUNDED, EX_RECEIVED, CLOSED, CLOSED_QC_FAIL}

QC_FAIL_REASONS = [
    "Used / signs of wear",
    "Damaged by customer",
    "Missing parts or packaging",
    "Wrong item returned",
    "Other",
]

TEAM = ["Yanvi", "Prakhar", "Arman", "Dishant", "Priyam"]


def now():
    return dt.datetime.now(IST)


def stamp():
    return now().strftime("%d %b %Y, %I:%M %p")


def iso():
    return now().isoformat()


# ---------------------------------------------------------------------------
# In-memory fallback (used until AIRTABLE_TOKEN is set)
# ---------------------------------------------------------------------------
_MEM = []
_SEQ = [0]


def _mem_create(fields):
    _SEQ[0] += 1
    rec = {"id": f"rec_local_{_SEQ[0]}", "fields": dict(fields)}
    _MEM.append(rec)
    return rec


def _mem_update(rec_id, fields):
    for r in _MEM:
        if r["id"] == rec_id:
            r["fields"].update(fields)
            return dict(r)
    raise KeyError(rec_id)


# ---------------------------------------------------------------------------
# Airtable
# ---------------------------------------------------------------------------
def _headers():
    return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}


def list_cases():
    """Every case, newest first."""
    if not LIVE:
        return sorted([dict(r) for r in _MEM],
                      key=lambda r: r["fields"].get("Created", ""), reverse=True)

    records, offset = [], None
    while True:
        params = {"pageSize": 100}
        if offset:
            params["offset"] = offset
        r = requests.get(API, headers=_headers(), params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        records.extend(data.get("records", []))
        offset = data.get("offset")
        if not offset:
            break
    return sorted(records, key=lambda r: r["fields"].get("Created", ""), reverse=True)


def create_case(fields):
    if not LIVE:
        return _mem_create(fields)
    r = requests.post(API, headers=_headers(),
                      json={"fields": fields, "typecast": True}, timeout=30)
    r.raise_for_status()
    return r.json()


def update_case(rec_id, fields):
    if not LIVE:
        return _mem_update(rec_id, fields)
    r = requests.patch(f"{API}/{rec_id}", headers=_headers(),
                       json={"fields": fields, "typecast": True}, timeout=30)
    r.raise_for_status()
    return r.json()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def next_case_id(case_type, records):
    prefix = "R" if case_type == "Return" else "X"
    n = 0
    for rec in records:
        cid = rec["fields"].get("Case ID", "")
        if cid.startswith(prefix + "-"):
            try:
                n = max(n, int(cid.split("-")[1]))
            except (ValueError, IndexError):
                pass
    return f"{prefix}-{n + 1:04d}"


def add_history(rec, line, who):
    old = rec["fields"].get("History", "")
    entry = f"{stamp()} — {line}" + (f" ({who})" if who else "")
    return (old + "\n" + entry).strip() if old else entry


def is_open(rec):
    return rec["fields"].get("Stage") not in DONE_STAGES
