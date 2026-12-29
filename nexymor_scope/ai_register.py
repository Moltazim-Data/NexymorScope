"""AI register: which AI tools does the company use, and who was trained?

Since 2 February 2025, Art. 4 of the EU AI Act asks companies that use AI systems
to make sure their staff have enough AI literacy. Keeping a record of tools and
trainings is the practical way to show this. This module keeps that record.
It is an organisational helper, not legal advice.
"""
from __future__ import annotations

from datetime import date

import pandas as pd

TOOL_COLUMNS = ["tool", "purpose", "department", "personal_data", "owner", "approved"]
TRAINING_COLUMNS = ["date", "person", "topic", "duration_min"]

CHECKLIST = [
    "Every AI tool in use is listed with its purpose and an owner.",
    "It is clear which tools may receive personal or confidential data.",
    "Staff who use AI received a short training (what it can do, limits, data rules).",
    "Trainings are recorded with date, person and topic.",
    "Company AI guidelines exist and staff know where to find them.",
    "AI outputs that affect customers are checked by a person.",
]


def empty_tools() -> pd.DataFrame:
    return pd.DataFrame(columns=TOOL_COLUMNS)


def empty_trainings() -> pd.DataFrame:
    return pd.DataFrame(columns=TRAINING_COLUMNS)


def readiness(tools: pd.DataFrame, trainings: pd.DataFrame, checklist_done: list[bool]) -> dict:
    """Simple 0-100 readiness score plus the gaps to fix."""
    gaps: list[str] = []
    n_tools = len(tools)
    if n_tools == 0:
        gaps.append("No AI tools listed yet.")
    unapproved = int((~tools["approved"].astype(bool)).sum()) if n_tools else 0
    if unapproved:
        gaps.append(f"{unapproved} tool(s) not approved yet.")
    no_owner = int((tools["owner"].fillna("").astype(str).str.strip() == "").sum()) if n_tools else 0
    if no_owner:
        gaps.append(f"{no_owner} tool(s) without an owner.")
    if len(trainings) == 0:
        gaps.append("No training recorded.")
    open_items = [c for c, done in zip(CHECKLIST, checklist_done) if not done]
    gaps += [f"Open: {c}" for c in open_items]
    score = round(100 * sum(bool(x) for x in checklist_done) / len(CHECKLIST)) if checklist_done else 0
    return {"score": score, "tools": n_tools, "trainings": len(trainings), "gaps": gaps}


def register_markdown(company: str, tools: pd.DataFrame, trainings: pd.DataFrame, result: dict) -> str:
    lines = [f"# AI register – {company}", f"Status date: {date.today().isoformat()}", "",
             f"Readiness: {result['score']} / 100 · Tools: {result['tools']} · Trainings: {result['trainings']}", "",
             "## AI tools", "", "| Tool | Purpose | Department | Personal data | Owner | Approved |",
             "|---|---|---|---|---|---|"]
    for _, r in tools.iterrows():
        lines.append(f"| {r['tool']} | {r['purpose']} | {r['department']} | {r['personal_data']} | "
                     f"{r['owner']} | {'yes' if bool(r['approved']) else 'no'} |")
    lines += ["", "## Trainings", "", "| Date | Person | Topic | Minutes |", "|---|---|---|---:|"]
    for _, r in trainings.iterrows():
        lines.append(f"| {r['date']} | {r['person']} | {r['topic']} | {r['duration_min']} |")
    lines += ["", "## Open points"] + [f"- {g}" for g in result["gaps"]] + \
             ["", "_Organisational record to support AI literacy (EU AI Act, Art. 4). Not legal advice._"]
    return "\n".join(lines) + "\n"
