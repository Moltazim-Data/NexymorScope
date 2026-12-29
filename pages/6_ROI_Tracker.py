"""ROI tracker: measure what each live automation really saves, month by month."""
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from nexymor_scope.scoring import score_processes
from nexymor_scope.tracker import (STATUSES, add_from_scored_row, automation_kpis, list_automations, log_month,
                                    portfolio, roi_table, set_status)
from nexymor_scope.ui import data, is_guest, market_sidebar, require, workspace

st.set_page_config(page_title="Nexymor Scope | ROI tracker", page_icon="📈", layout="wide")
code, settings = market_sidebar()
ws = workspace()
st.title("📈 ROI tracker")
st.caption("Promised vs. real: log each live automation once a month and show your client the money it saves.")
require("roi_tracker", ws["plan"])
con, owner = data()
if is_guest():
    st.info("Not signed in: tracked data is private to this browser tab and is deleted when you close it. Sign in to keep your monthly history.")
sym = settings["currency_symbol"]

with st.sidebar.expander("➕ Track a new automation", expanded=list_automations(con, owner=owner).empty):
    source = st.session_state.get("discovered")
    scored = score_processes(source if source is not None else pd.read_csv("data/sample_processes.csv"), settings)
    pick = st.selectbox("From the assessment", scored["process_name"])
    platform = st.text_input("Built with", "Power Automate")
    if st.button("Start tracking"):
        add_from_scored_row(con, scored[scored["process_name"] == pick].iloc[0].to_dict(), settings, platform=platform, owner=owner)
        st.rerun()

autos = list_automations(con, owner=owner)
if autos.empty:
    st.info("Nothing tracked yet. Add an automation from the assessment in the sidebar.")
    st.stop()

pf = portfolio(con, owner=owner)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Automations", len(pf))
c2.metric("Live", int((pf["status"] == "live").sum()))
c3.metric("Hours saved (tracked)", f"{pf['hours_saved'].sum():,.0f}")
c4.metric("Value saved (tracked)", f"{sym} {pf['value_saved'].sum():,.0f}")
st.dataframe(pf, hide_index=True, width="stretch")

label = st.selectbox("Automation", [f"{a.id} · {a.process_name}" for a in autos.itertuples()])
aid = int(label.split(" · ")[0])
a = autos.set_index("id").loc[aid]

left, right = st.columns([1, 2])
with left:
    st.markdown("#### Log a month")
    month = st.text_input("Month (YYYY-MM)", date.today().strftime("%Y-%m"))
    runs = st.number_input("Runs this month", 0.0, 1e7, float(a["baseline_runs_per_month"]))
    after = st.number_input("Minutes per case now", 0.0, 1e4, round(float(a["baseline_minutes_per_run"]) * 0.25, 1))
    errors = st.number_input("Errors / manual fixes", 0.0, 1e6, 0.0)
    if st.button("Save month", type="primary"):
        try:
            log_month(con, aid, month, runs, after, errors, owner=owner)
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))
    status = st.selectbox("Status", STATUSES, index=STATUSES.index(a["status"]))
    if status != a["status"]:
        set_status(con, aid, status, date.today().isoformat() if status == "live" else None, owner=owner)
        st.rerun()
with right:
    t = roi_table(con, aid, owner)
    k = automation_kpis(con, aid, owner)
    if t.empty:
        st.info("No month logged yet.")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Value saved", f"{sym} {k['value_saved']:,.0f}")
        m2.metric("ROI after build", "–" if k["roi_pct"] is None else f"{k['roi_pct']:.0f} %")
        m3.metric("Paid back in", k["paid_back_in"] or "not yet")
        m4.metric("Plan realised", "–" if k["avg_realisation_pct"] is None else f"{k['avg_realisation_pct']:.0f} %")
        line = alt.Chart(t).mark_line(point=True, color="#2E7D4F").encode(
            x=alt.X("month:N", title=None), y=alt.Y("cumulative_net:Q", title=f"Cumulative net value ({sym})"),
            tooltip=["month", "hours_saved", "value_saved", "cumulative_net", "plan_realisation_pct"])
        zero = alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(strokeDash=[4, 4], color="gray").encode(y="y:Q")
        st.altair_chart((line + zero).properties(height=300), width="stretch")
        st.dataframe(t, hide_index=True, width="stretch")
        st.download_button("Download monthly ROI report (CSV)", t.to_csv(index=False).encode(),
                           f"roi_{aid}.csv", "text/csv")
