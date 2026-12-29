"""Guided interview for SME owners who don't know scores, only their daily work."""
import pandas as pd
import streamlit as st

from nexymor_scope.interview import DATA, EXCEPTIONS, FREQUENCY, INPUT, RULES, answers_to_row
from nexymor_scope.scoring import score_processes

st.set_page_config(page_title="Nexymor Scope | Interview", page_icon="⚙️", layout="wide")
st.title("🗣️ Guided process interview")
st.caption("Answer in plain words. The tool converts the answers into numbers and scores.")

if "rows" not in st.session_state:
    st.session_state.rows = []

with st.form("interview", clear_on_submit=True):
    a = {
        "process_name": st.text_input("What is the task called?"),
        "department": st.text_input("Which team does it?"),
        "minutes_per_run": st.number_input("Minutes for one time", 1.0, 600.0, 10.0),
        "frequency": st.selectbox("How often?", list(FREQUENCY)),
        "volume": st.number_input("How many cases each time?", 1.0, 1000.0, 1.0),
        "error_rate_pct": st.slider("Mistakes out of 100 cases", 0, 100, 5),
        "rules": st.selectbox("How is it decided?", list(RULES)),
        "data": st.selectbox("Where does the information come from?", list(DATA)),
        "exceptions": st.selectbox("Special cases?", list(EXCEPTIONS)),
        "systems_count": st.number_input("How many programs are used?", 1, 20, 2),
        "input": st.selectbox("What starts the task?", list(INPUT)),
    }
    if st.form_submit_button("Add process"):
        try:
            st.session_state.rows.append(answers_to_row(a))
            st.success("Added.")
        except ValueError as exc:
            st.error(str(exc))

if st.session_state.rows:
    df = pd.DataFrame(st.session_state.rows)
    scored = score_processes(df)
    st.dataframe(scored[["process_name", "priority_group", "savings_eur_per_year", "payback_months",
                         "suggested_tool"]], hide_index=True, width="stretch")
    st.download_button("Download as CSV (use it in the main page or workspace)",
                       df.to_csv(index=False).encode("utf-8"), "interview_processes.csv", "text/csv")
    if st.button("Start over"):
        st.session_state.rows = []
        st.rerun()
