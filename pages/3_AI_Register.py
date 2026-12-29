"""AI register and AI-literacy checklist (EU AI Act, Art. 4) for one company."""
import streamlit as st

from nexymor_scope.ai_register import (CHECKLIST, empty_tools, empty_trainings, readiness,
                                        register_markdown)
from nexymor_scope.compliance import FRAMEWORKS, framework_readiness
from nexymor_scope.regions import REGIONS
from nexymor_scope.ui import market_sidebar, workspace

st.set_page_config(page_title="Nexymor Scope | AI register", page_icon="⚙️", layout="wide")
code, _settings = market_sidebar()
ws = workspace()
st.title("🛡️ AI register & AI literacy")
st.caption("List the AI tools in use and record trainings. Organisational helper, not legal advice.")

company = st.text_input("Company", "Example GmbH")

st.subheader("AI tools in use")
tools = st.data_editor(empty_tools().astype({"approved": bool}), num_rows="dynamic", hide_index=True,
                       width="stretch", column_config={
                           "approved": st.column_config.CheckboxColumn("Approved"),
                           "personal_data": st.column_config.SelectboxColumn("Personal data", options=["no", "yes", "unclear"])})

st.subheader("Trainings")
trainings = st.data_editor(empty_trainings(), num_rows="dynamic", hide_index=True, width="stretch")

st.subheader("Checklist")
fw_keys = list(FRAMEWORKS)
fw = st.selectbox("Framework", fw_keys, index=fw_keys.index(REGIONS[code]["framework"]),
                  format_func=lambda k: FRAMEWORKS[k]["name"])
items = FRAMEWORKS[fw]["items"]
answers = [st.checkbox(f"**{area}** – {text}", key=f"{fw}_{i}") for i, (area, text) in enumerate(items)]
fr = framework_readiness(fw, answers)
st.bar_chart(fr["by_area"], horizontal=True)
done = answers if fw == "eu_ai_act" else [False] * len(CHECKLIST)
if fw != "eu_ai_act":
    st.metric(fr["framework"], f"{fr['score']} / 100")

result = readiness(tools, trainings, done)
st.metric("Readiness", f"{result['score']} / 100")
for gap in result["gaps"]:
    st.write(f"- {gap}")

st.download_button("Download register (Markdown)", register_markdown(company, tools, trainings, result),
                   "ai_register.md", "text/markdown")
