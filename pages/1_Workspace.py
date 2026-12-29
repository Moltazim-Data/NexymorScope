"""Consultant workspace: clients, saved assessments, AI action plans."""
import pandas as pd
import streamlit as st

from nexymor_scope.ai_plan import generate_plan
from nexymor_scope.scoring import DEFAULT_SETTINGS, score_processes, summary, validate_processes
from nexymor_scope.storage import (STATUSES, add_client, delete_client, list_assessments,
                                    list_clients, load_assessment, save_assessment)

st.set_page_config(page_title="Nexymor Scope | Workspace", page_icon="⚙️", layout="wide")
from nexymor_scope.ui import data, is_guest, market_sidebar, workspace  # noqa: E402
_code, market_settings = market_sidebar()
workspace()
st.title("🗂️ Consultant workspace")
st.caption("Manage client companies, save assessments and create an action plan per process.")

con, owner = data()
if is_guest():
    st.info("You are not signed in: clients you add here are private to this browser tab and are deleted when you close it. Sign in to keep them.")

with st.sidebar.form("new_client", clear_on_submit=True):
    st.subheader("New client")
    name = st.text_input("Company name")
    industry = st.text_input("Industry")
    employees = st.number_input("Employees", 0, 100000, 10)
    city = st.text_input("City")
    if st.form_submit_button("Add client"):
        try:
            add_client(con, name, industry, int(employees), city, owner=owner)
            st.success(f"Added {name}")
        except Exception as exc:
            st.error(str(exc))

clients = list_clients(con, owner)
if clients.empty:
    st.info("No clients yet. Add the first one in the sidebar.")
    st.stop()

st.dataframe(clients, hide_index=True, width="stretch")
client_name = st.selectbox("Client", clients["name"])
client_id = int(clients.loc[clients["name"] == client_name, "id"].iloc[0])

assessments = list_assessments(con, client_id, owner)
options = ["➕ New assessment"] + [f"{r.id} · {r.title} ({r.status})" for r in assessments.itertuples()]
choice = st.selectbox("Assessment", options)

if choice.startswith("➕"):
    processes = pd.read_csv("data/sample_processes.csv").head(3)
    settings, meta = dict(market_settings), {"id": None, "title": f"Assessment {client_name}", "status": "draft"}
else:
    processes, settings, meta = load_assessment(con, int(choice.split(" · ")[0]), owner)

title = st.text_input("Title", meta["title"])
status = st.selectbox("Status", STATUSES, index=STATUSES.index(meta["status"]))
processes = st.data_editor(processes, num_rows="dynamic", hide_index=True, width="stretch")

if st.button("💾 Save assessment", type="primary"):
    problems = validate_processes(processes)
    if problems:
        st.error(" | ".join(problems))
    else:
        new_id = save_assessment(con, client_id, title, processes, settings, status, meta["id"], owner=owner)
        st.success(f"Saved (id {new_id}). Reload the page to see it in the list.")

if not validate_processes(processes):
    scored = score_processes(processes, settings)
    k = summary(scored)
    c1, c2, c3 = st.columns(3)
    c1.metric("Processes", k["processes"])
    c2.metric("Savings / year", f"{settings.get('currency_symbol', '€')} {k['potential_savings_eur_per_year']:,.0f}")
    c3.metric("Quick wins", k["quick_wins"])

    st.subheader("🤖 Action plan for one process")
    pick = st.selectbox("Process", scored["process_name"])
    language = st.radio("Plan language", ["English", "German", "French", "Spanish", "Arabic", "Japanese"], horizontal=True)
    if st.button("Create plan"):
        row = scored[scored["process_name"] == pick].iloc[0].to_dict()
        plan, source = generate_plan(row, language)
        st.caption("Written by AI from the calculated numbers" if source == "ai" else "Rule-based plan (no API key set)")
        st.markdown(plan)

with st.expander("Danger zone"):
    if st.button(f"Delete client '{client_name}' and all assessments"):
        delete_client(con, client_id, owner)
        st.warning("Deleted. Reload the page.")
