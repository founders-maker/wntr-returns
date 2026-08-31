"""
WNTR Returns & Exchanges — built for a phone.

Log a return or exchange and walk it through its steps, one button at a time.
Cases live in Airtable. Deployed on Streamlit Community Cloud.
"""

import streamlit as st

import store as S

st.set_page_config(page_title="WNTR Returns", page_icon="🧳",
                   layout="centered", initial_sidebar_state="collapsed")

# ---------------------------------------------------------------------------
# Look: white, big buttons, comfortable on a phone
# ---------------------------------------------------------------------------
st.markdown("""
<style>
  /* Stay white and readable even if the phone is set to dark mode. This is why
     .streamlit/config.toml is optional — everything it does is enforced here. */
  .stApp, .main, body { background: #ffffff !important; color: #1a1a1a !important; }
  .stApp p, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
  .stApp label, .stApp li, .stApp div { color: #1a1a1a; }
  .stApp .dim { color: #767676 !important; }
  .stApp .sub { color: #6b6b6b !important; }
  .stApp .empty { color: #8a8a8a !important; }
  .stApp .hist { color: #666 !important; }
  input, textarea, [data-baseweb="select"] > div, [data-baseweb="popover"] li {
    background: #ffffff !important; color: #1a1a1a !important;
  }
  [data-baseweb="tab-panel"], [data-testid="stTabs"] { background: transparent !important; }
  .block-container { padding: 1.1rem 1rem 4rem !important; max-width: 640px !important; }
  #MainMenu, footer, header, .stDeployButton, [data-testid="stToolbar"] { display: none !important; }

  /* Buttons big enough for a thumb. The wrapper is auto-width by default, so it
     has to stretch too — otherwise a 100%-wide button still comes out small. */
  [data-testid="stElementContainer"]:has([data-testid="stButton"]),
  [data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]),
  [data-testid="stElementContainer"]:has([data-testid="stFormSubmitButton"]) > div,
  .stButton, .stFormSubmitButton,
  [data-testid="stButton"], [data-testid="stFormSubmitButton"] { width: 100% !important; }
  .stButton > button, .stFormSubmitButton > button,
  [data-testid="stButton"] button, [data-testid="stFormSubmitButton"] button {
    min-height: 56px !important; font-size: 17px !important; font-weight: 600 !important;
    border-radius: 12px !important; width: 100% !important;
  }
  /* 16px inputs stop iOS zooming in on focus */
  input, textarea, .stTextInput input, .stNumberInput input {
    font-size: 16px !important; min-height: 44px !important;
  }
  label, .stRadio label, .stSelectbox label { font-size: 14px !important; }

  /* Radio choices as full-width rows */
  div[role="radiogroup"] > label {
    width: 100% !important; box-sizing: border-box !important;
    border: 1px solid #dcdcdc !important; border-radius: 12px !important;
    padding: 12px !important; margin-bottom: 8px !important; background: #fff !important;
  }
  .stTabs [data-baseweb="tab-list"] { gap: 2px; overflow-x: auto; }
  .stTabs [data-baseweb="tab"] { font-size: 15px; padding: 8px 12px; }

  h1 { font-size: 23px !important; margin-bottom: 2px !important; }
  .sub { color: #6b6b6b; font-size: 13px; margin: 0 0 10px; }
  .case { border: 1px solid #e8e8e8; border-radius: 14px; padding: 13px 14px;
          margin-bottom: 10px; }
  .case-top { display: flex; justify-content: space-between; align-items: center;
              gap: 8px; margin-bottom: 6px; flex-wrap: wrap; }
  .cid { font-weight: 700; font-size: 16px; }
  .pill { font-size: 12px; font-weight: 700; padding: 4px 9px; border-radius: 999px;
          white-space: nowrap; }
  .case-line { font-size: 14px; line-height: 1.5; }
  .dim { color: #767676; }
  .empty { color: #8a8a8a; font-size: 14px; padding: 16px 2px; }
  .hist { font-size: 13px; color: #666; line-height: 1.6; margin-top: 8px;
          border-top: 1px solid #eee; padding-top: 8px; }
  .step-head { font-size: 15px; font-weight: 600; margin: 4px 0 8px; }
</style>
""", unsafe_allow_html=True)

STAGE_STYLE = {
    S.RETURN_REQUESTED: ("#fdf3d6", "#7a5c00"),
    S.RETURN_RECEIVED: ("#fdead6", "#8a4400"),
    S.RETURN_REFUNDED: ("#e2f5e8", "#166534"),
    S.EX_REQUESTED: ("#fdf3d6", "#7a5c00"),
    S.EX_PICKED_UP: ("#fdead6", "#8a4400"),
    S.EX_DISBURSED: ("#d9f0f5", "#0b5c6b"),
    S.EX_RECEIVED: ("#e2f5e8", "#166534"),
    S.CLOSED: ("#e2f5e8", "#166534"),
    S.CLOSED_QC_FAIL: ("#fde8e6", "#a3170f"),
}


def esc(t):
    return str(t or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def pill(stage):
    bg, fg = STAGE_STYLE.get(stage, ("#eee", "#444"))
    return f"<span class='pill' style='background:{bg};color:{fg}'>{esc(stage)}</span>"


# ---------------------------------------------------------------------------
# Password gate — the app URL is public, the app itself is not
# ---------------------------------------------------------------------------
def locked():
    password = S.cfg("APP_PASSWORD")
    if not password or st.session_state.get("unlocked"):
        return False
    st.markdown("<h1>WNTR Returns</h1>"
                "<p class='sub'>Enter the team password to continue.</p>",
                unsafe_allow_html=True)
    with st.form("gate"):
        typed = st.text_input("Password", type="password", label_visibility="collapsed",
                              placeholder="Password")
        if st.form_submit_button("Enter", type="primary"):
            if typed == password:
                st.session_state.unlocked = True
                st.rerun()
            else:
                st.error("That password isn't right.")
    return True


if locked():
    st.stop()


# ---------------------------------------------------------------------------
# Data — cached briefly so a tap doesn't re-hit Airtable every time
# ---------------------------------------------------------------------------
@st.cache_data(ttl=30, show_spinner=False)
def cases():
    return S.list_cases()


def refresh():
    cases.clear()


def find(rec_id):
    return next((r for r in cases() if r["id"] == rec_id), None)


def card(rec):
    f = rec["fields"]
    out = [f"<div class='case'><div class='case-top'>"
           f"<span class='cid'>{esc(f.get('Case ID'))}</span>{pill(f.get('Stage'))}</div>",
           f"<div class='case-line'><b>{esc(f.get('Order Number'))}</b>"
           + (f" · {esc(f.get('Customer'))}" if f.get("Customer") else "") + "</div>"]
    if f.get("Product"):
        out.append(f"<div class='case-line dim'>{esc(f['Product'])}</div>")
    tail = [x for x in (f.get("Return Label / AWB"), f.get("Courier"),
                        ("QC " + f["QC Result"]) if f.get("QC Result") else None,
                        ("by " + f["Logged By"]) if f.get("Logged By") else None) if x]
    if tail:
        out.append(f"<div class='case-line dim'>{esc(' · '.join(tail))}</div>")
    return "".join(out) + "</div>"


def case_list(open_ones=True):
    recs = [r for r in cases() if S.is_open(r) == open_ones]
    if not recs:
        return ("<div class='empty'>Nothing open right now.</div>" if open_ones
                else "<div class='empty'>No closed cases yet.</div>")
    return "".join(card(r) for r in recs)


def summary(rec):
    f = rec["fields"]
    out = [f"<div class='case'><div class='case-top'>"
           f"<span class='cid'>{esc(f.get('Case ID'))} · {esc(f.get('Type'))}</span>"
           f"{pill(f.get('Stage'))}</div>",
           f"<div class='case-line'><b>{esc(f.get('Order Number'))}</b>"
           + (f" · {esc(f.get('Customer'))}" if f.get("Customer") else "") + "</div>"]
    if f.get("Product"):
        out.append(f"<div class='case-line dim'>{esc(f['Product'])}</div>")
    if f.get("Reason for request"):
        out.append(f"<div class='case-line dim'>Reason: {esc(f['Reason for request'])}</div>")
    if f.get("Return Label / AWB"):
        out.append(f"<div class='case-line dim'>Label {esc(f['Return Label / AWB'])}"
                   + (f" · {esc(f['Courier'])}" if f.get("Courier") else "") + "</div>")
    if f.get("QC Result"):
        line = "QC " + esc(f["QC Result"])
        if f.get("QC Fail Reason"):
            line += " — " + esc(f["QC Fail Reason"])
        if f.get("QC Notes"):
            line += f"<br><span class='dim'>{esc(f['QC Notes'])}</span>"
        out.append(f"<div class='case-line'>{line}</div>")
    if f.get("Refund Amount"):
        line = f"Refund ₹{f['Refund Amount']:,.0f}"
        if f.get("Refund Reference"):
            line += " · ref " + esc(f["Refund Reference"])
        out.append(f"<div class='case-line'>{line}</div>")
    if f.get("Exchange Product"):
        line = "Sent: " + esc(f["Exchange Product"])
        if f.get("Exchange AWB"):
            line += " · " + esc(f["Exchange AWB"])
        out.append(f"<div class='case-line'>{line}</div>")
    if f.get("History"):
        out.append("<div class='hist'>"
                   + "<br>".join(esc(h) for h in f["History"].split("\n")) + "</div>")
    return "".join(out) + "</div>"


def advance(rec_id, stage, extra, note, who):
    rec = find(rec_id)
    fields = dict(extra or {})
    if stage:
        fields["Stage"] = stage
    fields["History"] = S.add_history(rec, note, who)
    fields["Last Updated"] = S.iso()
    S.update_case(rec_id, fields)
    refresh()
    st.session_state.flash = f"{rec['fields'].get('Case ID', '')} — {note}."
    st.rerun()


# ---------------------------------------------------------------------------
# Screen
# ---------------------------------------------------------------------------
st.markdown("<h1>WNTR Returns</h1><p class='sub'>Returns &amp; exchanges — log a case, "
            "then move it one step at a time.</p>", unsafe_allow_html=True)

if not S.LIVE:
    st.warning("No Airtable token set — cases are only kept until this app restarts.",
               icon="⚠️")

if st.session_state.get("flash"):
    st.success(st.session_state.pop("flash"), icon="✅")

tab_new, tab_update, tab_open, tab_done = st.tabs(["New", "Update", "Open", "Done"])

# --------------------------------------------------------------------- New
with tab_new:
    with st.form("new_case", clear_on_submit=True):
        c_type = st.radio("What is this?", ["Return", "Exchange"], horizontal=False)
        order = st.text_input("Order number", placeholder="#10412")
        customer = st.text_input("Customer name")
        product = st.text_input("Product", placeholder="Strunk Cabin — Moss")
        reason = st.text_input("Reason given by customer")
        awb = st.text_input("Return label / AWB", placeholder="Blank if not issued yet")
        courier = st.text_input("Courier", placeholder="Delhivery")
        who = st.selectbox("Logged by", S.TEAM, index=None, placeholder="Choose", key="logged_by")
        notes = st.text_area("Notes", height=80)

        if st.form_submit_button("Create case", type="primary"):
            order = (order or "").strip()
            if not order:
                st.error("Please enter an order number.")
            else:
                if order[0].isdigit():
                    order = "#" + order
                cid = S.next_case_id(c_type, cases())
                S.create_case({
                    "Case ID": cid,
                    "Order Number": order,
                    "Type": c_type,
                    "Stage": S.RETURN_REQUESTED if c_type == "Return" else S.EX_REQUESTED,
                    "Customer": (customer or "").strip(),
                    "Product": (product or "").strip(),
                    "Reason for request": (reason or "").strip(),
                    "Return Label / AWB": (awb or "").strip(),
                    "Courier": (courier or "").strip(),
                    "Logged By": who or "",
                    "Notes": (notes or "").strip(),
                    "History": f"{S.stamp()} — {c_type} logged" + (f" ({who})" if who else ""),
                    "Created": S.iso(),
                    "Last Updated": S.iso(),
                })
                refresh()
                st.session_state.flash = f"{cid} created for {order}. Open it under Update."
                st.rerun()

# ------------------------------------------------------------------ Update
with tab_update:
    all_cases = cases()
    if not all_cases:
        st.markdown("<div class='empty'>No cases yet. Log one under New.</div>",
                    unsafe_allow_html=True)
    else:
        labels = {}
        for r in all_cases:
            f = r["fields"]
            mark = "" if S.is_open(r) else "✓ "
            labels[r["id"]] = (f"{mark}{f.get('Case ID', '?')} · "
                               f"{f.get('Order Number', '')} · {f.get('Stage', '')}")

        rec_id = st.selectbox("Which case?", list(labels), format_func=labels.get,
                              index=None, placeholder="Choose a case", key="pick")
        who = st.selectbox("Who is doing this?", S.TEAM, index=None, placeholder="Choose",
                           key="actor")

        if rec_id:
            rec = find(rec_id)
            stage = rec["fields"].get("Stage")
            qc = rec["fields"].get("QC Result")
            st.markdown(summary(rec), unsafe_allow_html=True)

            # -------- Return: bag has come back
            if stage == S.RETURN_REQUESTED:
                st.markdown("<div class='step-head'>Has the bag come back to the "
                            "warehouse?</div>", unsafe_allow_html=True)
                if st.button("Bag received at warehouse", type="primary", key="b_received"):
                    advance(rec_id, S.RETURN_RECEIVED, {}, "Bag received at warehouse", who)

            # -------- Return: QC
            elif stage == S.RETURN_RECEIVED and not qc:
                st.markdown("<div class='step-head'>Run QC on the returned bag.</div>",
                            unsafe_allow_html=True)
                if st.button("QC passed", type="primary", key="b_pass"):
                    advance(rec_id, S.RETURN_RECEIVED, {"QC Result": "Passed"},
                            "QC passed", who)
                fail_reason = st.radio("If it failed, why?", S.QC_FAIL_REASONS, index=None, key="qc_reason")
                qc_notes = st.text_area("QC notes (optional)", height=80, key="qc_notes")
                if st.button("QC failed", key="b_fail"):
                    if not fail_reason:
                        st.error("Choose why QC failed first.")
                    else:
                        advance(rec_id, S.CLOSED_QC_FAIL,
                                {"QC Result": "Failed", "QC Fail Reason": fail_reason,
                                 "QC Notes": (qc_notes or "").strip()},
                                f"QC failed — {fail_reason}", who)

            # -------- Return: refund
            elif stage == S.RETURN_RECEIVED and qc == "Passed":
                st.markdown("<div class='step-head'>QC passed. Mark this once the money "
                            "is sent.</div>", unsafe_allow_html=True)
                amount = st.number_input("Refund amount (₹)", min_value=0, step=100, value=0, key="r_amount")
                ref = st.text_input("Payment reference", key="r_ref")
                if st.button("Refund disbursed — close case", type="primary", key="b_refund"):
                    advance(rec_id, S.RETURN_REFUNDED,
                            {"Refund Amount": float(amount), "Refund Reference": ref.strip()},
                            f"Refund disbursed ₹{amount:,.0f}", who)

            # -------- Exchange: picked up
            elif stage == S.EX_REQUESTED:
                st.markdown("<div class='step-head'>Has the courier collected the bag?</div>",
                            unsafe_allow_html=True)
                e_awb = st.text_input("Return label / AWB", key="ex_awb")
                e_courier = st.text_input("Courier", key="ex_courier")
                if st.button("Picked up", type="primary", key="b_pickup"):
                    advance(rec_id, S.EX_PICKED_UP,
                            {"Return Label / AWB": e_awb.strip(),
                             "Courier": e_courier.strip()},
                            f"Picked up on return label {e_awb.strip() or '—'}", who)

            # -------- Exchange: replacement sent
            elif stage == S.EX_PICKED_UP:
                st.markdown("<div class='step-head'>Send the replacement out.</div>",
                            unsafe_allow_html=True)
                x_product = st.text_input("Replacement sent", key="x_product")
                x_awb = st.text_input("Outbound AWB", key="x_awb")
                if st.button("Exchange disbursed", type="primary", key="b_disburse"):
                    advance(rec_id, S.EX_DISBURSED,
                            {"Exchange Product": x_product.strip(),
                             "Exchange AWB": x_awb.strip()},
                            f"Exchange disbursed — {x_product.strip() or 'replacement sent'}",
                            who)

            # -------- Exchange: original back
            elif stage == S.EX_DISBURSED:
                st.markdown("<div class='step-head'>Last step — the original arriving back "
                            "closes the case.</div>", unsafe_allow_html=True)
                if st.button("Received back — close case", type="primary", key="b_exback"):
                    advance(rec_id, S.EX_RECEIVED, {},
                            "Original received back at warehouse — case closed", who)

            else:
                st.info("This case is complete. Nothing left to do.", icon="✅")

# -------------------------------------------------------------------- Open
with tab_open:
    st.markdown(case_list(True), unsafe_allow_html=True)
    if st.button("Refresh", key="b_refresh"):
        refresh()
        st.rerun()

# -------------------------------------------------------------------- Done
with tab_done:
    st.markdown(case_list(False), unsafe_allow_html=True)
