"""Shared Streamlit pieces: market selector, workspace plan and feature gates."""
from __future__ import annotations

import os

import streamlit as st

from nexymor_scope.billing import PLANS, can, cheapest_plan_with, get_or_create_workspace, price
from nexymor_scope.regions import REGIONS, settings_for
from nexymor_scope.shopify_access import check_access
from nexymor_scope.storage import connect

def _demo() -> bool:
    """Demo mode (all features on) unless NEXYMOR_DEMO = "0" in the environment or Streamlit secrets."""
    value = os.environ.get("NEXYMOR_DEMO")
    if value is None:
        try:
            value = str(st.secrets.get("NEXYMOR_DEMO", "1"))
        except Exception:
            value = "1"
    return value != "0"


DEMO = _demo()


@st.cache_resource
def db():
    """The permanent database: DATABASE_URL (Supabase/Postgres) if set, else the local file."""
    return connect()


def single_user() -> bool:
    """NEXYMOR_SINGLE_USER = "1": your own local copy, one permanent space, no sign-in needed."""
    return os.environ.get("NEXYMOR_SINGLE_USER") == "1"


def data():
    """(connection, owner) for the current visitor. Never shared between customers.

    - signed-in customer -> permanent database, rows owned by their email
    - anyone else        -> a private in-memory database for this browser session only
    """
    if single_user():
        return db(), ""
    acc = st.session_state.get("access")
    if acc and acc.get("ok") and acc.get("email"):
        return db(), acc["email"]
    if "private_db" not in st.session_state:
        st.session_state["private_db"] = connect(":memory:")
    return st.session_state["private_db"], "guest"


def is_guest() -> bool:
    return data()[1] == "guest"


def store_link() -> str | None:
    """Shop page where plans are sold (secret STORE_URL)."""
    url = os.environ.get("STORE_URL")
    if not url:
        try:
            url = st.secrets.get("STORE_URL")
        except Exception:
            url = None
    return url


def market_sidebar() -> tuple[str, dict]:
    """Market + editable assumptions. Returns (region code, scoring settings)."""
    codes = list(REGIONS)
    default = st.session_state.get("region", "US")
    code = st.sidebar.selectbox("🌍 Market", codes, index=codes.index(default),
                                format_func=lambda c: f"{REGIONS[c]['name']} ({REGIONS[c]['currency']})")
    st.session_state["region"] = code
    base = settings_for(code)
    sym = base["currency_symbol"]
    with st.sidebar.expander("Assumptions (edit for your client)", expanded=False):
        base["hourly_cost_eur"] = st.number_input(f"Hourly cost ({sym})", 1.0, 100000.0, base["hourly_cost_eur"])
        base["automation_share"] = st.slider("Share of manual time removed", 0.1, 1.0, base["automation_share"], 0.05)
        base["rework_minutes"] = st.number_input("Minutes to fix one error", 0.0, 240.0, base["rework_minutes"])
        base["build_cost_per_hour_eur"] = st.number_input(f"Build cost per hour ({sym})", 0.0, 100000.0,
                                                          base["build_cost_per_hour_eur"])
        base["running_cost_eur_per_month"] = st.number_input(f"Running cost / automation / month ({sym})", 0.0,
                                                             1000000.0, base["running_cost_eur_per_month"])
        st.caption("Market defaults are starting assumptions, not statistics. Use your client's numbers.")
    return code, base


def _sign_in_box() -> None:
    """Sidebar sign-in with email + Shopify order number."""
    acc = st.session_state.get("access")
    if acc and acc.get("ok"):
        st.sidebar.success(f"Signed in · {PLANS[acc['plan']]['label']} until {acc['paid_until']}")
        if st.sidebar.button("Sign out"):
            st.session_state.pop("access", None)
            st.rerun()
        return
    with st.sidebar.expander("🔑 Sign in (paid plans)", expanded=False):
        email = st.text_input("Email used at checkout", key="login_email")
        order = st.text_input("Order number (e.g. #1001)", key="login_order")
        if st.button("Sign in", key="login_btn"):
            try:
                result = check_access(email, order)
            except Exception as exc:  # Shopify not connected or offline
                result = {"ok": False, "reason": f"Sign-in is not available right now ({type(exc).__name__})."}
            if result.get("ok"):
                st.session_state["access"] = result
                st.rerun()
            else:
                st.error(result["reason"])
        st.caption("No plan yet? Buy one in the Nexymor store – the order number is in your confirmation email.")


def database_status() -> None:
    """Connect to the permanent database once at start (creates the tables) and show the result."""
    from nexymor_scope.db import database_url, url_problems
    url = database_url()
    if not url:
        return
    problems = url_problems(url)
    if problems:
        st.sidebar.error("DATABASE_URL in Secrets needs fixing: " + "; ".join(problems) + ".")
        return
    try:
        db()
        st.sidebar.caption("🟢 Database connected")
    except Exception as exc:  # wrong URL or password, network
        st.sidebar.error(f"Database not reachable ({type(exc).__name__}). Check DATABASE_URL in Secrets.")


def workspace() -> dict:
    database_status()
    con, owner = data()
    ws = dict(get_or_create_workspace(con, region=st.session_state.get("region", "US"), owner=owner))
    acc = st.session_state.get("access")
    if acc and acc.get("ok"):
        ws["plan"] = acc["plan"]
    if not single_user():
        _sign_in_box()
    st.sidebar.caption(f"Plan: **{PLANS[ws['plan']]['label']}**" + (" · demo mode (all features on)" if DEMO else ""))
    return ws


def require(feature: str, plan: str) -> None:
    """Stop the page with an upgrade box when the plan does not include the feature."""
    if DEMO or can(plan, feature):
        return
    need = cheapest_plan_with(feature)
    cur = REGIONS[st.session_state.get("region", "US")]["currency"]
    st.info(f"🔒 This is a **{PLANS[need]['label']}** feature "
            f"(from {price(need, cur)} {cur}/month, 14-day free trial).")
    store_url = store_link()
    if store_url:
        st.link_button("Get a plan in the Nexymor store →", store_url)
    else:
        st.markdown("See **💳 Plans** in the menu.")
    st.caption("Already bought? Sign in with your email and order number in the sidebar.")
    st.stop()
