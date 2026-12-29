"""AI process discovery: turn free text into a scored-ready process list.

Paste SOPs, job descriptions, meeting notes or a description like
"Every day our office manager types about 40 supplier invoices from PDF into Xero,
about 5 minutes each". The module finds the processes and fills the columns that
scoring.py needs.

Two engines:
- rules: regex + keyword heuristics, offline, free, always available
- ai:    Claude returns strict JSON; every row is validated, bad rows are dropped

Privacy: redact() removes emails, phone numbers, IBANs and card-like numbers
BEFORE any text leaves the machine.
"""
from __future__ import annotations

import json
import os
import re

import pandas as pd

from nexymor_scope.scoring import INPUT_TYPES, REQUIRED_COLUMNS, validate_processes

DEFAULT_MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-haiku-5-5")

# ---------- privacy ----------
_PATTERNS = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email]"),
    (re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,4})?\b"), "[iban]"),
    (re.compile(r"\b(?:\d[ -]?){13,19}\b"), "[number]"),
    (re.compile(r"(?<!\w)\+?\d[\d ()/.-]{7,}\d"), "[phone]"),
]


def redact(text: str) -> str:
    for pattern, label in _PATTERNS:
        text = pattern.sub(label, text)
    return text


# ---------- rule engine ----------
_UNIT_RUNS = {"day": 21, "working day": 21, "week": 4.33, "month": 1, "quarter": 1 / 3, "year": 1 / 12}
_WORD_FREQ = [("several times a day", 60), ("multiple times a day", 60), ("hourly", 168), ("daily", 21),
              ("every day", 21), ("each day", 21), ("twice a week", 8.7), ("weekly", 4.33),
              ("every week", 4.33), ("each week", 4.33), ("monthly", 1), ("every month", 1),
              ("each month", 1), ("quarterly", 1 / 3), ("yearly", 1 / 12), ("annually", 1 / 12)]
_INPUT_KEYWORDS = [  # first match wins, order matters
    ("document", ["invoice", "receipt", "pdf", "scan", "contract", "delivery note", "document", "id card"]),
    ("email", ["email", "e-mail", "inbox", "mailbox", "outlook", "gmail"]),
    ("spreadsheet", ["excel", "spreadsheet", "google sheet", "csv", "sheet", "report", "pivot"]),
    ("form", ["form", "request", "application", "booking", "registration", "survey", "onboarding"]),
    ("desktop_app", ["legacy", "desktop", "mainframe", "terminal", "old software", "citrix", "sap gui"]),
    ("system", ["crm", "erp", "shopify", "salesforce", "hubspot", "xero", "quickbooks", "api", "sync",
                "copy data", "between systems", "datev", "sap"]),
]
_DEPARTMENTS = [
    ("Finance", ["invoice", "payment", "accounting", "xero", "quickbooks", "expense", "payroll", "bank", "datev"]),
    ("HR", ["holiday", "leave", "vacation", "onboarding", "candidate", "recruit", "timesheet", "employee"]),
    ("Sales", ["quote", "offer", "lead", "crm", "salesforce", "hubspot", "proposal", "order"]),
    ("Customer Service", ["ticket", "complaint", "customer email", "support", "return", "refund"]),
    ("Operations", ["stock", "inventory", "delivery", "shipping", "warehouse", "booking", "schedule", "shift"]),
    ("Marketing", ["newsletter", "social", "campaign", "ads", "seo", "content"]),
    ("Management", ["report", "kpi", "dashboard", "board"]),
]
_SPLIT = re.compile(r"(?:\n\s*[-*•\d.)]+\s*|\n{2,}|(?<=[.!?])\s+(?=[A-Z]))")
_NUM = r"(\d+(?:[.,]\d+)?)"


def _num(x: str) -> float:
    return float(x.replace(",", "."))


def _runs_per_month(s: str) -> tuple[float | None, bool]:
    low = s.lower()
    m = re.search(_NUM + r"\s*(?:x|times|cases|items|invoices|emails|orders|requests|tickets|documents|"
                  r"receipts|bookings|reports|forms)?\s*(?:per|a|each|every|/)\s*(working day|day|week|month|"
                  r"quarter|year)", low)
    if m:
        return _num(m.group(1)) * _UNIT_RUNS[m.group(2)], True
    for phrase, runs in _WORD_FREQ:
        if phrase in low:
            vol = re.search(r"(?:about|around|approx\.?|~)?\s*" + _NUM + r"\s+(?!min|hour|h\b|sec)[a-z]+", low)
            mult = _num(vol.group(1)) if vol and _num(vol.group(1)) < 10000 else 1
            return runs * mult, True
    return None, False


def _minutes(s: str) -> tuple[float | None, bool]:
    low = s.lower()
    m = re.search(_NUM + r"\s*(?:-|to)?\s*(?:\d+\s*)?(min|minutes|mins|hours|hour|hrs|h)\b", low)
    if not m:
        return None, False
    val = _num(m.group(1))
    return (val * 60 if m.group(2).startswith("h") else val), True


def _first_match(low: str, table, default):
    for label, words in table:
        if any(w in low for w in words):
            return label
    return default


def _name(sentence: str) -> str:
    s = re.sub(r"\s+", " ", sentence).strip(" .-*•")
    return (s[:70] + "…") if len(s) > 71 else s


def extract_processes_rules(text: str) -> pd.DataFrame:
    """Find process-like sentences and map them to the scoring columns."""
    rows = []
    for raw in _SPLIT.split(text or ""):
        sentence = raw.strip()
        if len(sentence) < 15:
            continue
        runs, has_runs = _runs_per_month(sentence)
        minutes, has_min = _minutes(sentence)
        if not (has_runs or has_min):
            continue  # not a recurring task
        low = sentence.lower()
        input_type = _first_match(low, _INPUT_KEYWORDS, "system")
        manual = any(w in low for w in ["manual", "by hand", "copy", "type", "re-enter", "retype", "paper", "print"])
        paper = any(w in low for w in ["paper", "print", "phone", "fax", "handwritten"])
        confidence = round(0.35 + 0.3 * has_runs + 0.25 * has_min + 0.1 * manual, 2)
        rows.append({
            "process_name": _name(sentence),
            "department": _first_match(low, _DEPARTMENTS, "Operations"),
            "minutes_per_run": round(minutes if minutes else 10, 1),
            "runs_per_month": round(runs if runs else 20, 1),
            "error_rate_pct": 8 if manual else 4,
            "rule_based": 4 if manual else 3,
            "data_digital": 1 if paper else (3 if input_type in ("document", "email") else 4),
            "exceptions": 2,
            "systems_count": 2 if input_type in ("system", "spreadsheet", "document") else 1,
            "input_type": input_type,
            "confidence": min(confidence, 1.0),
            "evidence": sentence[:240],
        })
    return pd.DataFrame(rows, columns=REQUIRED_COLUMNS + ["confidence", "evidence"])


# ---------- AI engine ----------
AI_SYSTEM = (
    "You extract recurring manual business processes from text for an automation assessment. "
    "Return ONLY a JSON array. Each item has exactly these keys: "
    "process_name (short, max 70 chars), department, minutes_per_run (number), runs_per_month (number), "
    "error_rate_pct (0-100), rule_based (1-5, 5 = fixed rules), data_digital (1-5, 5 = all digital), "
    "exceptions (1-5, 5 = many special cases), systems_count (integer >= 1), "
    f"input_type (one of {', '.join(INPUT_TYPES)}), confidence (0-1), evidence (the source sentence). "
    "Use numbers stated in the text; when a number is missing, give a cautious estimate and a confidence below 0.6. "
    "Never include personal data."
)


def _parse_json_array(text: str) -> list[dict]:
    start, end = text.find("["), text.rfind("]")
    if start < 0 or end <= start:
        raise ValueError("No JSON array in AI answer")
    data = json.loads(text[start:end + 1])
    if not isinstance(data, list):
        raise ValueError("AI answer is not a list")
    return [d for d in data if isinstance(d, dict)]


def _clean_rows(items: list[dict]) -> pd.DataFrame:
    good = []
    for item in items:
        row = {c: item.get(c) for c in REQUIRED_COLUMNS}
        row["confidence"] = float(item.get("confidence", 0.5) or 0.5)
        row["evidence"] = str(item.get("evidence", ""))[:240]
        if not validate_processes(pd.DataFrame([row])[REQUIRED_COLUMNS]):
            good.append(row)
    return pd.DataFrame(good, columns=REQUIRED_COLUMNS + ["confidence", "evidence"])


def discover(text: str, use_ai: bool = True, client=None) -> tuple[pd.DataFrame, str]:
    """Return (process table, engine). Engine is 'ai' or 'rules'. The text is redacted first."""
    safe = redact(text)
    if not use_ai or (client is None and not os.environ.get("ANTHROPIC_API_KEY")):
        return extract_processes_rules(safe), "rules"
    try:
        if client is None:
            import anthropic
            client = anthropic.Anthropic()
        msg = client.messages.create(model=DEFAULT_MODEL, max_tokens=2500, system=AI_SYSTEM,
                                     messages=[{"role": "user", "content": safe[:20000]}])
        answer = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        table = _clean_rows(_parse_json_array(answer))
        if table.empty:
            return extract_processes_rules(safe), "rules"
        return table, "ai"
    except Exception:  # network, key, quota or bad JSON: never break the app
        return extract_processes_rules(safe), "rules"
