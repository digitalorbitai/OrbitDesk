"""Staff dashboard. Run from frontend/: `streamlit run app.py`."""

from __future__ import annotations

import streamlit as st

import dashboard_core as core
import data

st.set_page_config(page_title="After-Hours Call Dashboard", page_icon="🦷", layout="wide")

PURPOSE_OPTIONS = ["all"] + list(core.TASK_TYPE_LABELS)
STATUS_OPTIONS = ["active", "all", "to-do", "in progress", "complete", "task missing"]
PRIORITY_OPTIONS = ["all", "urgent", "high", "normal", "low"]
PERIODS = {"24h": "Last 24 hours", "week": "Last 7 days", "month": "This month", "custom": "Custom"}


# ------------------------------------------------------------------ auth ----

def login_view() -> None:
    _, middle, _ = st.columns([1, 1, 1])
    with middle:
        st.title("Dental Receptionist")
        st.caption("Sign in to your office dashboard")
        with st.form("login"):
            email = st.text_input("Email address")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Sign in", use_container_width=True)
        if not submitted:
            return
        try:
            client = data.make_client()
            profile = data.sign_in(client, email, password)
        except RuntimeError as exc:
            st.error(str(exc))
            return
        except Exception:  # noqa: BLE001 - do not reveal which part failed
            st.error("Login failed. Check your email and password.")
            return
        if profile is None:
            st.error("No authorized staff profile found for this account.")
            return
        st.session_state.client = client
        st.session_state.profile = profile
        st.session_state.practice = data.load_practice_name(client)
        st.rerun()


def sign_out() -> None:
    try:
        st.session_state.client.auth.sign_out()
    finally:
        st.session_state.clear()
        st.rerun()


# ----------------------------------------------------------------- helpers --

def load_period(period: str, start, end) -> tuple[list[dict], list[dict]] | None:
    """Load (and cache per session) calls and tasks for the period."""
    rng = core.get_date_range(period, start, end)
    if rng is None:
        return None
    if rng[0] > rng[1]:
        st.error("The start date cannot be after the end date.")
        return None
    key = (period, str(start), str(end))
    if st.session_state.get("data_key") != key or st.session_state.get("stale"):
        with st.spinner("Loading dashboard..."):
            st.session_state.data = data.load_calls_and_tasks(st.session_state.client, *rng)
        st.session_state.data_key = key
        st.session_state.stale = False
    return st.session_state.data


def pager(name: str, items: list, signature: object = None) -> list:
    """Render prev/next controls and return the current page of items."""
    state_key, sig_key = f"page_{name}", f"sig_{name}"
    if st.session_state.get(sig_key) != signature:
        st.session_state[state_key] = 1
        st.session_state[sig_key] = signature
    page_items, page, total_pages = core.paginate(items, st.session_state.get(state_key, 1))
    st.session_state[state_key] = page

    first = (page - 1) * core.PAGE_SIZE + 1 if items else 0
    last = min(page * core.PAGE_SIZE, len(items))
    prev_col, info_col, next_col = st.columns([1, 4, 1])
    if prev_col.button("Previous", key=f"prev_{name}", disabled=page <= 1):
        st.session_state[state_key] = page - 1
        st.rerun()
    info_col.caption(f"Showing {first}–{last} of {len(items)} · Page {page} of {total_pages}")
    if next_col.button("Next", key=f"next_{name}", disabled=page >= total_pages):
        st.session_state[state_key] = page + 1
        st.rerun()
    return page_items


@st.dialog("Call details", width="large")
def call_dialog(call: dict, task: dict | None) -> None:
    granted = core.is_consent_granted(call)
    c1, c2 = st.columns(2)
    c1.markdown(f"**Received:** {core.format_datetime(call.get('created_at'))}")
    c1.markdown(f"**Duration:** {core.format_duration(call.get('call_duration_seconds'))}")
    c1.markdown(f"**Consent:** {core.display_value(call.get('consent_status'))}")
    c1.markdown(f"**Patient name:** {core.display_value(call.get('patient_name'))}")
    c1.markdown(f"**Phone:** {core.call_display_phone(call)}")
    if not granted:
        st.info("AI consent was not granted. Only limited call details are stored.")
        return
    c1.markdown(f"**Patient type:** {core.display_value(call.get('patient_type'))}")
    c2.markdown(f"**Purpose:** {core.format_purpose(call.get('call_purpose'))}")
    c2.markdown(f"**Service:** {core.display_value(call.get('service_requested'))}")
    c2.markdown(f"**Reason for visit:** {core.display_value(call.get('reason_for_visit'))}")
    c2.markdown(f"**Preferred appointment:** {core.display_value(call.get('preferred_appointment_datetime'))}")
    c2.markdown(f"**Existing appointment:** {core.display_value(call.get('existing_appointment_datetime'))}")
    c2.markdown(f"**Preferred callback:** {core.display_value(call.get('preferred_callback_time'))}")
    c2.markdown(f"**Priority:** {core.display_value(call.get('priority'))}")
    st.markdown("**Summary**")
    st.write(core.call_summary(call, task))
    st.markdown("**Suggested action**")
    st.write(core.follow_up_action(task) if task else core.display_value(call.get("suggested_action")))
    if call.get("transcript"):
        with st.expander("Transcript"):
            st.text(call["transcript"])


def calls_table(name: str, calls: list[dict], tasks_by_call: dict[int, dict], limited: bool) -> None:
    page_calls = pager(name, calls)
    for call in page_calls:
        cols = st.columns([2, 2, 2, 3, 1])
        cols[0].write(core.format_datetime(call.get("created_at")))
        cols[1].write(core.call_display_name(call))
        cols[2].write(core.call_display_phone(call))
        cols[3].write(
            core.display_value(call.get("consent_status")) if limited
            else core.call_summary(call, tasks_by_call.get(call["id"]))
        )
        if cols[4].button("View", key=f"view_{name}_{call['id']}"):
            call_dialog(call, tasks_by_call.get(call["id"]))


# -------------------------------------------------------------- dashboard ---

def dashboard_view() -> None:
    profile = st.session_state.profile
    head, user = st.columns([4, 1])
    head.caption("After-Hours Call Dashboard")
    head.title(st.session_state.practice)
    user.markdown(f"**{profile.get('full_name') or 'Office user'}**  \n{profile.get('role') or 'Team member'}")
    if user.button("Sign out"):
        sign_out()

    with st.container(border=True):
        st.subheader("Reporting period")
        st.caption("All dashboard figures and tables use this period.")
        period = st.radio("Period", list(PERIODS), format_func=PERIODS.get, horizontal=True,
                          label_visibility="collapsed")
        start = end = None
        if period == "custom":
            d1, d2 = st.columns(2)
            start = d1.date_input("Start date", value=None)
            end = d2.date_input("End date", value=None, min_value=start)
        if st.button("Refresh"):
            st.session_state.stale = True

    loaded = load_period(period, start, end)
    if loaded is None:
        if period == "custom":
            st.info("Choose a start and end date.")
        return
    calls, tasks = loaded

    # KPIs
    m = core.compute_metrics(calls, tasks)
    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Total calls", m["total_calls"], help="Calls in selected period")
    k2.metric("Appointment requests", m["appointment_requests"], help="With a task to do or in progress")
    k3.metric("Active tasks", m["active_tasks"], help=f"{m['to_do']} to do · {m['in_progress']} in progress")
    k4.metric("Total call minutes", m["call_minutes"], help="Combined duration in selected period")

    tasks_by_call: dict[int, dict] = {}
    for task in tasks:  # newest first; keep the newest per call
        if task.get("call_id") is not None:
            tasks_by_call.setdefault(task["call_id"], task)

    # Follow-up tasks
    st.header("Follow-up Tasks")
    with st.expander("Filters", expanded=False):
        f1, f2, f3, f4 = st.columns(4)
        f5, f6, f7 = st.columns(3)
        filters = core.Filters(
            name=f1.text_input("Caller name"),
            phone=f2.text_input("Phone"),
            purpose=f3.selectbox("Type", PURPOSE_OPTIONS, format_func=lambda v: v if v == "all" else core.format_purpose(v)),
            summary=f4.text_input("Summary contains"),
            action=f5.text_input("Action contains"),
            priority=f6.selectbox("Priority", PRIORITY_OPTIONS),
            status=f7.selectbox("Status", STATUS_OPTIONS),
        )
    rows = core.build_follow_up_rows(calls, tasks, filters)
    st.caption(f"{len(rows)} follow-ups")
    for row in pager("followup", rows, filters.signature()):
        task, call = row["task"], row["call"]
        cols = st.columns([1.5, 2, 2, 3, 3, 1.2, 1.6, 1])
        cols[0].write(core.task_type(call))
        cols[1].write(core.call_display_name(call))
        cols[2].write(core.call_display_phone(call) if call else (task or {}).get("caller_phone") or "—")
        cols[3].write(core.call_summary(call, task))
        cols[4].write(core.follow_up_action(task))
        cols[5].write((task or {}).get("priority") or (call or {}).get("priority") or "Normal")
        if row["missing"]:
            cols[6].warning("Task missing")
        else:
            current = task["status"] if task["status"] in core.VALID_TASK_STATUSES else "To-Do"
            choice = cols[6].selectbox(
                "Status", core.VALID_TASK_STATUSES, index=core.VALID_TASK_STATUSES.index(current),
                key=f"status_{task['id']}", label_visibility="collapsed",
            )
            if choice != current:
                try:
                    data.update_task_status(st.session_state.client, task, choice)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Unable to update task: {exc}")
                st.session_state.stale = True
                st.rerun()
        if call and cols[7].button("View", key=f"view_fu_{(task or call)['id']}_{row['missing']}"):
            call_dialog(call, task)

    # Consent declined / not granted
    limited = [c for c in calls if not core.is_consent_granted(c)]
    st.header("Consent Declined")
    st.caption(f"Limited call records where AI consent was not granted. {len(limited)} calls")
    calls_table("limited", limited, tasks_by_call, limited=True)

    # All calls (granted)
    granted = [c for c in calls if core.is_consent_granted(c)]
    st.header("All Calls")
    st.caption(f"All calls where AI consent was granted. {len(granted)} calls")
    calls_table("all", granted, tasks_by_call, limited=False)


if "client" not in st.session_state:
    login_view()
else:
    dashboard_view()
