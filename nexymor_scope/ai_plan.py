"""AI action plan for one scored process.

Design rule: the AI never invents numbers. All numbers (hours, euros, payback)
come from scoring.py and are passed in. The model only writes the plan text.
Without an API key the module returns a rule-based plan, so the app always works.

Set ANTHROPIC_API_KEY (and optionally ANTHROPIC_MODEL) to use Claude.
"""
from __future__ import annotations

import os

DEFAULT_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")

SYSTEM_PROMPT = (
    "You are an automation consultant for small and medium-sized companies. "
    "Write a short, practical implementation plan for ONE business process. "
    "Use ONLY the numbers given to you; never invent new numbers, prices or savings. "
    "Do not name personal data. Write in {language}. "
    "Structure: 1) Goal (1 sentence) 2) Steps (max 6, numbered, each with who does it) "
    "3) Risks and data protection (max 3 bullets) 4) How to measure success (max 3 bullets)."
)

FALLBACK_STEPS = {
    "form": ["Replace the paper/PDF form with a digital form (e.g. Microsoft Forms or Power Apps).",
             "Store each submission in one list or table (SharePoint list, Dataverse or Excel online).",
             "Add an automatic notification to the responsible person.",
             "Add a status column and a simple dashboard for open cases."],
    "email": ["Collect the emails in one shared mailbox or folder.",
              "Use rules or AI classification to sort them by type.",
              "Extract the key fields into a list and create a task automatically.",
              "Send an automatic confirmation to the sender."],
    "document": ["Collect all documents in one inbox or folder.",
                 "Test AI document extraction on 20 real examples and measure the accuracy.",
                 "Send low-confidence cases to a person for checking (human in the loop).",
                 "Transfer approved data to the target system."],
    "spreadsheet": ["Clean the source table and fix the column names.",
                    "Automate the copy/merge step with a flow or Power Query.",
                    "Build a report that refreshes automatically.",
                    "Remove the manual copy-paste step."],
    "desktop_app": ["Check first whether the program has an export or an API.",
                    "If not, record the clicks with a desktop RPA tool on a test system.",
                    "Add error handling and a log of every run.",
                    "Plan a replacement of the old program in the long term."],
    "system": ["Check the available connectors or API of both systems.",
               "Map the fields between the systems.",
               "Build the sync flow with error notifications.",
               "Test with real data before switching off the manual step."],
}


def facts_from_row(row: dict) -> dict:
    keys = ["process_name", "department", "priority_group", "hours_per_month", "hours_saved_per_year",
            "savings_eur_per_year", "build_cost_eur", "payback_months", "suggested_tool",
            "feasibility_score", "value_score", "input_type", "error_rate_pct", "currency"]
    return {k: row.get(k) for k in keys}


def build_prompt(facts: dict) -> str:
    lines = [f"- {k.replace('_eur', '')}: {v}" for k, v in facts.items() if v is not None]
    return "Process facts (calculated, do not change them):\n" + "\n".join(lines)


def fallback_plan(facts: dict) -> str:
    steps = FALLBACK_STEPS.get(facts.get("input_type"), FALLBACK_STEPS["system"])
    payback = facts.get("payback_months")
    payback_txt = "does not pay back with the current assumptions" if payback in (None, "") or payback != payback \
        else f"pays back in about {payback} months"
    out = [f"### {facts.get('process_name')} – {facts.get('priority_group')}",
           f"**Goal:** save about {facts.get('hours_saved_per_year')} hours per year "
           f"({facts.get('currency') or 'EUR'} {facts.get('savings_eur_per_year')}); the first version {payback_txt}.",
           f"**Suggested tool:** {facts.get('suggested_tool')}", "", "**Steps**"]
    out += [f"{i}. {s}" for i, s in enumerate(["Map the process with the person who does it today (30 min)."]
                                                  + steps + ["Run a 2-week pilot and compare time per case."], 1)]
    out += ["", "**Risks and data protection**",
            "- Check which personal data is processed (GDPR) and who can see it.",
            "- Keep a person in charge of special cases.",
            "- If an AI tool is used, record it in the AI register and train the users (AI governance).",
            "", "**Measure success**",
            "- Minutes per case before vs. after", "- Error rate before vs. after",
            "- Share of cases that run without manual work"]
    return "\n".join(out)


def generate_plan(row: dict, language: str = "English", client=None) -> tuple[str, str]:
    """Return (plan_text, source) where source is 'ai' or 'rules'."""
    facts = facts_from_row(row)
    key = os.environ.get("ANTHROPIC_API_KEY")
    if client is None and not key:
        return fallback_plan(facts), "rules"
    try:
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        msg = client.messages.create(
            model=DEFAULT_MODEL, max_tokens=900,
            system=SYSTEM_PROMPT.format(language=language),
            messages=[{"role": "user", "content": build_prompt(facts)}])
        text = "".join(block.text for block in msg.content if getattr(block, "type", "") == "text")
        return (text.strip() or fallback_plan(facts)), "ai"
    except Exception as exc:  # network, key or quota problems: never break the app
        return fallback_plan(facts) + f"\n\n_(AI not available: {type(exc).__name__}. Rule-based plan shown.)_", "rules"
