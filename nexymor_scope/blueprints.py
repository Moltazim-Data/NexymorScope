"""Build blueprints: from "what to automate" to "how to build it", on the client's platform.

For every scored process the module writes a step-by-step build plan for the chosen
platform (Power Automate, Zapier, Make, n8n, UiPath, Zoho Flow): trigger, actions,
human-in-the-loop step, error handling and the KPI to track in the ROI tracker.
The plan is vendor-neutral underneath: one generic recipe per input type, translated
into each platform's own building blocks.
"""
from __future__ import annotations

import json

PLATFORMS = ["Power Automate", "Zapier", "Make", "n8n", "UiPath", "Zoho Flow"]

STACKS = {
    "Microsoft 365": "Power Automate",
    "Google Workspace": "Zapier",
    "Mixed SaaS tools": "Make",
    "Self-hosted / open source": "n8n",
    "Zoho": "Zoho Flow",
}

# generic action -> platform building block
VOCAB = {
    "trigger_form":      {"Power Automate": "Microsoft Forms – When a new response is submitted",
                          "Zapier": "Typeform / Google Forms – New Entry", "Make": "Webhooks – Custom webhook",
                          "n8n": "Form Trigger node", "UiPath": "Integration Service – Form trigger",
                          "Zoho Flow": "Zoho Forms – New entry"},
    "trigger_email":     {"Power Automate": "Office 365 Outlook – When a new email arrives (V3)",
                          "Zapier": "Gmail / Outlook – New Email Matching Search", "Make": "Email – Watch emails",
                          "n8n": "Email Trigger (IMAP) node", "UiPath": "Integration Service – Email received",
                          "Zoho Flow": "Zoho Mail – New email"},
    "trigger_document":  {"Power Automate": "SharePoint / OneDrive – When a file is created",
                          "Zapier": "Google Drive / Dropbox – New File in Folder", "Make": "Google Drive – Watch files",
                          "n8n": "Google Drive Trigger node", "UiPath": "Document Understanding – queue item",
                          "Zoho Flow": "Zoho WorkDrive – New file"},
    "trigger_spreadsheet": {"Power Automate": "Recurrence (schedule) + Excel Online – List rows",
                            "Zapier": "Schedule by Zapier + Google Sheets – Lookup rows",
                            "Make": "Scheduler + Google Sheets – Search rows", "n8n": "Schedule Trigger + Spreadsheet node",
                            "UiPath": "Time trigger + Excel activities", "Zoho Flow": "Schedule + Zoho Sheet"},
    "trigger_system":    {"Power Automate": "Connector trigger (e.g. When a record is created)",
                          "Zapier": "App trigger (New Record / New Order)", "Make": "App module – Watch records",
                          "n8n": "App Trigger node or Webhook node", "UiPath": "Integration Service – Record created",
                          "Zoho Flow": "App trigger"},
    "trigger_desktop":   {"Power Automate": "Power Automate Desktop – scheduled desktop flow",
                          "Zapier": "Not suited – use an RPA tool", "Make": "Not suited – use an RPA tool",
                          "n8n": "Not suited – use an RPA tool", "UiPath": "Attended / unattended robot (Orchestrator)",
                          "Zoho Flow": "Not suited – use an RPA tool"},
    "ai_extract":        {"Power Automate": "AI Builder – Extract information from invoices/documents",
                          "Zapier": "AI by Zapier – Extract data / Document parser",
                          "Make": "AI module (OpenAI / Claude / Document AI) – Extract", "n8n": "AI Agent / Information Extractor node",
                          "UiPath": "Document Understanding – Extract", "Zoho Flow": "Zia / custom function – Extract"},
    "ai_classify":       {"Power Automate": "AI Builder – Category classification",
                          "Zapier": "AI by Zapier – Categorize", "Make": "AI module – Classify text",
                          "n8n": "Text Classifier node", "UiPath": "Communications Mining – Classify",
                          "Zoho Flow": "Zia / custom function – Classify"},
    "write_record":      {"Power Automate": "Dataverse / SharePoint list – Add a row",
                          "Zapier": "Google Sheets / Airtable / CRM – Create Record", "Make": "App module – Create a record",
                          "n8n": "App node – Create", "UiPath": "Integration Service – Create record",
                          "Zoho Flow": "Zoho Creator / CRM – Create record"},
    "approval":          {"Power Automate": "Approvals – Start and wait for an approval",
                          "Zapier": "Slack / Teams – Send message + Zapier Interfaces approval",
                          "Make": "Slack / Teams message + Webhook response", "n8n": "Wait node (on webhook) + Slack/Teams",
                          "UiPath": "Action Center – Create task", "Zoho Flow": "Approval via Zoho Cliq"},
    "notify":            {"Power Automate": "Teams / Outlook – Post message", "Zapier": "Slack / Email – Send",
                          "Make": "Slack / Email – Send", "n8n": "Slack / Email node", "UiPath": "Send notification",
                          "Zoho Flow": "Zoho Cliq / Mail – Send"},
    "report":            {"Power Automate": "Power BI dataset refresh", "Zapier": "Looker Studio / Sheets summary",
                          "Make": "Looker Studio / Sheets summary", "n8n": "Database + Metabase/Grafana",
                          "UiPath": "Insights dashboard", "Zoho Flow": "Zoho Analytics"},
    "rpa_steps":         {"Power Automate": "Desktop flow – UI elements / recorder",
                          "Zapier": "–", "Make": "–", "n8n": "–", "UiPath": "UI Automation activities (Click, Type Into)",
                          "Zoho Flow": "–"},
}

RECIPES = {
    "form":        ["trigger_form", "write_record", "approval", "notify", "report"],
    "email":       ["trigger_email", "ai_classify", "ai_extract", "write_record", "notify", "report"],
    "document":    ["trigger_document", "ai_extract", "approval", "write_record", "notify", "report"],
    "spreadsheet": ["trigger_spreadsheet", "write_record", "report", "notify"],
    "system":      ["trigger_system", "write_record", "notify", "report"],
    "desktop_app": ["trigger_desktop", "rpa_steps", "write_record", "notify"],
}

STEP_GOAL = {
    "trigger_form": "Start the flow when a new form entry arrives",
    "trigger_email": "Start when an email arrives in the shared mailbox",
    "trigger_document": "Start when a new document lands in the inbox folder",
    "trigger_spreadsheet": "Run on a schedule and read the source table",
    "trigger_system": "Start when a record is created or changed in the source system",
    "trigger_desktop": "Start the robot on a schedule on a dedicated machine",
    "ai_extract": "Extract the key fields (AI). Confidence below 80% goes to a person",
    "ai_classify": "Sort the message by type (AI) and route it",
    "write_record": "Write the clean data into the target system or list",
    "approval": "Human in the loop: a person approves exceptions and low-confidence cases",
    "notify": "Tell the owner (success) and send errors to a monitored channel",
    "report": "Log every run so the ROI tracker can measure real savings",
    "rpa_steps": "Replay the clicks in the old program (check for an export/API first)",
}


def recommend_platform(input_type: str, stack: str = "Microsoft 365", region_platforms: list[str] | None = None) -> str:
    if input_type == "desktop_app":
        return "Power Automate" if stack == "Microsoft 365" else "UiPath"
    if stack in STACKS:
        return STACKS[stack]
    return (region_platforms or ["Zapier"])[0]


def build_blueprint(row: dict, platform: str) -> dict:
    if platform not in PLATFORMS:
        raise ValueError(f"Unknown platform '{platform}'")
    input_type = row.get("input_type", "system")
    steps = [{"step": i, "goal": STEP_GOAL[a], "generic": a, "build_with": VOCAB[a][platform]}
             for i, a in enumerate(RECIPES.get(input_type, RECIPES["system"]), 1)]
    warnings = []
    if any(s["build_with"].startswith(("Not suited", "–")) for s in steps):
        warnings.append(f"{platform} cannot drive desktop programs. Use Power Automate Desktop or UiPath.")
    if float(row.get("feasibility_score", 100) or 0) < 35:
        warnings.append("Low feasibility: simplify and standardise the process before building.")
    return {
        "schema": "nexymor-scope-blueprint/v1",
        "process_name": row.get("process_name"), "input_type": input_type, "platform": platform,
        "steps": steps,
        "kpis": ["runs per month", "minutes per case after automation", "error / exception rate",
                 "share of cases fully automated"],
        "test_plan": ["Run on 20 real past cases", "Compare output with the manual result",
                      "Go live in parallel for 2 weeks, then switch off the manual step"],
        "warnings": warnings,
    }


def blueprint_markdown(bp: dict) -> str:
    lines = [f"## {bp['process_name']} → {bp['platform']}", "",
             "| # | What | Build with |", "|---:|---|---|"]
    lines += [f"| {s['step']} | {s['goal']} | {s['build_with']} |" for s in bp["steps"]]
    lines += ["", "**Track in the ROI tracker:** " + ", ".join(bp["kpis"]),
              "", "**Test plan:** " + " → ".join(bp["test_plan"])]
    lines += [f"> ⚠️ {w}" for w in bp["warnings"]]
    return "\n".join(lines) + "\n"


def blueprints_json(blueprints: list[dict]) -> str:
    return json.dumps(blueprints, indent=2, ensure_ascii=False)
