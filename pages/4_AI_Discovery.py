"""AI process discovery: paste notes, SOPs or job descriptions -> process list."""
import pandas as pd
import streamlit as st

from nexymor_scope.discovery import discover
from nexymor_scope.scoring import REQUIRED_COLUMNS, score_processes, validate_processes
from nexymor_scope.ui import market_sidebar, require, workspace

st.set_page_config(page_title="Nexymor Scope | AI discovery", page_icon="🔎", layout="wide")
code, settings = market_sidebar()
ws = workspace()
st.title("🔎 AI process discovery")
st.caption("Paste SOPs, meeting notes, job descriptions or emails. Nexymor Scope finds the recurring manual "
           "processes and fills the table for you. Emails, phone numbers, IBANs and card numbers are removed "
           "before anything is sent to the AI.")

EXAMPLE = """- Every day our office manager types about 40 supplier invoices from PDF into Xero, about 5 minutes each.
- Holiday requests come by email, around 30 per month; HR copies them into an Excel sheet (3 min each).
- Each week sales copies new leads from the web form into HubSpot by hand, 2 hours per week.
- Customer support answers about 25 'where is my order' emails a day, 4 minutes each, by checking Shopify.
- Every month finance builds the KPI report in Excel from 3 exports, about 6 hours."""

text = st.text_area("Your text", EXAMPLE, height=220)
file = st.file_uploader("…or upload a .txt / .md file", type=["txt", "md"])
if file:
    text = file.read().decode("utf-8", errors="ignore")
use_ai = st.toggle("Use AI (Claude) – falls back to the offline rule engine", value=True)
if use_ai:
    require("discovery_ai", ws["plan"])

if st.button("Find processes", type="primary"):
    table, engine = discover(text, use_ai=use_ai)
    st.session_state["discovery_table"], st.session_state["discovery_engine"] = table, engine

table = st.session_state.get("discovery_table")
if table is not None:
    if table.empty:
        st.warning("No recurring process found. Add how often (e.g. '20 per week') and how long (e.g. '5 min').")
        st.stop()
    st.caption("Found by AI" if st.session_state["discovery_engine"] == "ai" else "Found by the offline rule engine")
    st.markdown("Check and correct the rows – low confidence means the number was estimated.")
    edited = st.data_editor(table, num_rows="dynamic", hide_index=True, width="stretch",
                            column_config={"confidence": st.column_config.ProgressColumn("Confidence", min_value=0, max_value=1),
                                           "evidence": st.column_config.TextColumn("Source sentence", width="large")})
    problems = validate_processes(edited[REQUIRED_COLUMNS])
    if problems:
        st.error(" | ".join(problems))
        st.stop()
    scored = score_processes(edited[REQUIRED_COLUMNS], settings)
    sym = settings["currency_symbol"]
    c1, c2, c3 = st.columns(3)
    c1.metric("Processes", len(scored))
    c2.metric("Savings potential / year", f"{sym} {scored['savings_eur_per_year'].sum():,.0f}")
    c3.metric("Quick wins", int((scored["priority_group"] == "Quick win").sum()))
    if st.button("➡️ Use this list in the assessment"):
        st.session_state["discovered"] = edited[["process_name"] + REQUIRED_COLUMNS[1:]].copy()
        st.switch_page("app.py")
