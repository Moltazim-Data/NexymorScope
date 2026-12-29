"""AI governance checklists for several markets, on top of the AI register.

One register of AI tools and trainings (ai_register.py), checked against the
framework that fits the client's market:
- EU AI Act, Art. 4 (AI literacy, applies since 2 Feb 2025)
- NIST AI Risk Management Framework 1.0 (US, voluntary): Govern, Map, Measure, Manage
- UK AI regulation white paper (2023): five cross-sector principles
- Singapore Model AI Governance Framework (2nd ed.): four areas
Organisational helper to show good practice. Not legal advice.
"""
from __future__ import annotations

from nexymor_scope.ai_register import CHECKLIST as EU_CHECKLIST

FRAMEWORKS = {
    "eu_ai_act": {
        "name": "EU AI Act – Art. 4 AI literacy",
        "binding": True,
        "items": [("AI literacy", c) for c in EU_CHECKLIST],
    },
    "nist_ai_rmf": {
        "name": "NIST AI RMF 1.0 (US, voluntary)",
        "binding": False,
        "items": [
            ("Govern", "An AI policy names who approves, owns and reviews each AI tool."),
            ("Govern", "Staff using AI got training on limits, data rules and escalation."),
            ("Map", "Every AI tool is listed with its purpose, users and the data it touches."),
            ("Map", "Uses that affect customers, money or employees are flagged as higher risk."),
            ("Measure", "Output quality is checked on real samples (accuracy, errors, bias)."),
            ("Measure", "Each automation logs runs and exceptions so problems are visible."),
            ("Manage", "Higher-risk outputs have a human review step before they take effect."),
            ("Manage", "There is a process to report, fix and record AI incidents."),
        ],
    },
    "uk_principles": {
        "name": "UK AI principles (2023 white paper)",
        "binding": False,
        "items": [
            ("Safety, security & robustness", "AI tools are tested before use and monitored in use."),
            ("Transparency & explainability", "People know when AI is used and can get an explanation."),
            ("Fairness", "Outputs affecting people are checked for unfair results; UK GDPR is respected."),
            ("Accountability & governance", "Each AI tool has a named owner and an approval record."),
            ("Contestability & redress", "Customers and staff can challenge an AI-supported decision."),
        ],
    },
    "sg_model_framework": {
        "name": "Singapore Model AI Governance Framework",
        "binding": False,
        "items": [
            ("Internal governance", "Roles and responsibilities for AI use are clear and documented."),
            ("Human involvement", "The level of human oversight is set per use case by its risk."),
            ("Operations management", "Data quality, testing and monitoring are in place for each tool."),
            ("Stakeholder communication", "Customers are told how AI is used and how to give feedback."),
        ],
    },
}


def framework_readiness(framework: str, done: list[bool]) -> dict:
    if framework not in FRAMEWORKS:
        raise KeyError(f"Unknown framework '{framework}'")
    items = FRAMEWORKS[framework]["items"]
    if len(done) != len(items):
        raise ValueError(f"Expected {len(items)} answers, got {len(done)}")
    by_area: dict[str, list[bool]] = {}
    for (area, _), ok in zip(items, done):
        by_area.setdefault(area, []).append(bool(ok))
    return {
        "framework": FRAMEWORKS[framework]["name"],
        "score": round(100 * sum(map(bool, done)) / len(items)),
        "by_area": {a: round(100 * sum(v) / len(v)) for a, v in by_area.items()},
        "open": [text for (_, text), ok in zip(items, done) if not ok],
    }
