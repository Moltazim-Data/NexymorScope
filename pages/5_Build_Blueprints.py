"""Build blueprints: how to build each automation on the client's platform."""
import pandas as pd
import streamlit as st

from nexymor_scope.blueprints import PLATFORMS, STACKS, blueprint_markdown, blueprints_json, build_blueprint, recommend_platform
from nexymor_scope.regions import REGIONS
from nexymor_scope.scoring import score_processes
from nexymor_scope.ui import market_sidebar, require, workspace

st.set_page_config(page_title="Nexymor Scope | Blueprints", page_icon="🛠️", layout="wide")
code, settings = market_sidebar()
ws = workspace()
st.title("🛠️ Build blueprints")
st.caption("From 'what to automate' to 'how to build it': trigger, steps, human check and KPIs, "
           "on the platform your client already uses.")
require("blueprints", ws["plan"])

source = st.session_state.get("discovered")
if source is None:
    source = pd.read_csv("data/sample_processes.csv")
scored = score_processes(source, settings)

stack = st.selectbox("Client's main tools", list(STACKS) + ["Not sure"])
top = st.slider("Blueprints for the top … processes", 1, len(scored), min(5, len(scored)))
override = st.selectbox("Platform", ["Recommended"] + PLATFORMS)

bps = []
for row in scored.head(top).to_dict("records"):
    platform = override if override != "Recommended" else recommend_platform(
        row["input_type"], stack, REGIONS[code]["platforms"])
    bp = build_blueprint(row, platform)
    bps.append(bp)
    with st.expander(f"{row['process_name']} · {row['priority_group']} · {platform}", expanded=len(bps) == 1):
        st.markdown(blueprint_markdown(bp))

md = "\n".join(blueprint_markdown(b) for b in bps)
c1, c2 = st.columns(2)
c1.download_button("Download blueprints (Markdown)", md, "nexymor_scope_blueprints.md", "text/markdown")
c2.download_button("Download blueprints (JSON)", blueprints_json(bps), "nexymor_scope_blueprints.json", "application/json")
