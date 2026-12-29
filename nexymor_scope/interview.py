"""Guided interview: turn plain-language answers into one process row.

Many SME owners do not know their 'feasibility score'. They do know answers like
"we do it about 20 times a week" or "the data comes on paper". This module maps
such answers to the numeric columns that scoring.py expects.
"""
from __future__ import annotations

FREQUENCY = {  # label -> runs per month
    "several times a day": 60, "daily": 21, "several times a week": 12,
    "weekly": 4, "monthly": 1,
}
RULES = {  # label -> rule_based (1-5)
    "always the same steps": 5, "mostly the same, few decisions": 4,
    "mix of rules and judgement": 3, "often needs experience": 2, "every case is different": 1,
}
DATA = {  # label -> data_digital (1-5)
    "already in a system / database": 5, "in Excel or online forms": 4,
    "in emails or PDFs": 3, "mix of paper and digital": 2, "on paper or by phone": 1,
}
EXCEPTIONS = {  # label -> exceptions (1-5)
    "almost never": 1, "rarely": 2, "sometimes": 3, "often": 4, "very often": 5,
}
INPUT = {  # label -> input_type
    "online or paper form": "form", "emails": "email", "documents / invoices / PDFs": "document",
    "Excel / spreadsheets": "spreadsheet", "an old desktop program": "desktop_app",
    "data from another software": "system",
}

QUESTIONS = [
    ("process_name", "What is the task called?", None),
    ("department", "Which team does it?", None),
    ("minutes_per_run", "How many minutes does it take one time?", None),
    ("frequency", "How often is it done?", FREQUENCY),
    ("volume", "How many times each time it is done (e.g. 5 invoices per day)?", None),
    ("error_rate_pct", "Out of 100 cases, how many have a mistake?", None),
    ("rules", "How does the person decide what to do?", RULES),
    ("data", "Where does the information come from?", DATA),
    ("exceptions", "How often are there special cases?", EXCEPTIONS),
    ("systems_count", "How many programs are used (Excel, email, ERP …)?", None),
    ("input", "What starts the task?", INPUT),
]


def answers_to_row(a: dict) -> dict:
    """Convert one set of interview answers into a scoring row. Raises ValueError on bad input."""
    def pick(mapping: dict, key: str):
        value = a.get(key)
        if value not in mapping:
            raise ValueError(f"Answer for '{key}' must be one of: {', '.join(mapping)}")
        return mapping[value]

    minutes = float(a.get("minutes_per_run", 0))
    volume = float(a.get("volume", 1) or 1)
    errors = float(a.get("error_rate_pct", 0))
    systems = int(a.get("systems_count", 1) or 1)
    if minutes <= 0:
        raise ValueError("Minutes per run must be more than 0.")
    if not 0 <= errors <= 100:
        raise ValueError("Mistakes must be between 0 and 100 out of 100.")
    if volume <= 0 or systems <= 0:
        raise ValueError("Volume and number of programs must be at least 1.")
    name = str(a.get("process_name", "")).strip()
    if not name:
        raise ValueError("The task needs a name.")

    return {
        "process_name": name,
        "department": str(a.get("department", "")).strip() or "General",
        "minutes_per_run": minutes,
        "runs_per_month": pick(FREQUENCY, "frequency") * volume,
        "error_rate_pct": errors,
        "rule_based": pick(RULES, "rules"),
        "data_digital": pick(DATA, "data"),
        "exceptions": pick(EXCEPTIONS, "exceptions"),
        "systems_count": systems,
        "input_type": pick(INPUT, "input"),
    }
