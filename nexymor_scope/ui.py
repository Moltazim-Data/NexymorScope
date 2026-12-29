"""Shared Streamlit pieces: market selector, workspace plan and feature gates."""
from __future__ import annotations

import os

import streamlit as st

from nexymor_scope.billing import PLANS, can, cheapest_plan_with, get_or_create_workspace, price
from nexymor_scope.regions import REGIONS, settings_for
from nexymor_scope.storage import connect

DEMO = os.environ.get("NEXYMOR_DEMO", "1") != "0"  # public demo: every feature unlocked


@st.cache_resource
def db():
    return connect()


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


def workspace() -> dict:
    ws = get_or_create_workspace(db(), region=st.session_state.get("region", "US"))
    plan = ws["plan"]
    st.sidebar.caption(f"Plan: **{PLANS[plan]['label']}**" + (" · demo mode (all features on)" if DEMO else ""))
    return ws


def require(feature: str, plan: str) -> None:
    """Stop the page with an upgrade box when the plan does not include the feature."""
    if DEMO or can(plan, feature):
        return
    need = cheapest_plan_with(feature)
    cur = REGIONS[st.session_state.get("region", "US")]["currency"]
    st.info(f"🔒 This is a **{PLANS[need]['label']}** feature "
            f"(from {price(need, cur)} {cur}/month, 14-day free trial).")
    st.page_link("pages/7_Plans_and_Billing.py", label="See plans →")
    st.stop()
