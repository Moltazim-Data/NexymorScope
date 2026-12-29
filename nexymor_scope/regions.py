"""Markets: currency, default cost assumptions, tool ecosystem and AI governance framework.

Nexymor Scope v3 works worldwide. Each market gives sensible STARTING assumptions
(hourly cost of office work, build rate of an automation freelancer, running cost
of one automation). They are editable defaults, not market statistics: the user
always overrides them with the client's real numbers.
"""
from __future__ import annotations

from nexymor_scope.scoring import DEFAULT_SETTINGS

REGIONS: dict[str, dict] = {
    "US": {"name": "United States", "currency": "USD", "symbol": "$",
           "hourly_cost": 45, "build_rate": 95, "running": 120,
           "platforms": ["Zapier", "Make", "Power Automate", "n8n"], "framework": "nist_ai_rmf"},
    "UK": {"name": "United Kingdom", "currency": "GBP", "symbol": "£",
           "hourly_cost": 32, "build_rate": 75, "running": 90,
           "platforms": ["Power Automate", "Zapier", "Make", "n8n"], "framework": "uk_principles"},
    "EU": {"name": "European Union (DACH, FR, …)", "currency": "EUR", "symbol": "€",
           "hourly_cost": 35, "build_rate": 60, "running": 100,
           "platforms": ["Power Automate", "Make", "n8n", "Zapier"], "framework": "eu_ai_act"},
    "CA": {"name": "Canada", "currency": "CAD", "symbol": "C$",
           "hourly_cost": 42, "build_rate": 95, "running": 130,
           "platforms": ["Zapier", "Power Automate", "Make", "n8n"], "framework": "nist_ai_rmf"},
    "AU": {"name": "Australia", "currency": "AUD", "symbol": "A$",
           "hourly_cost": 50, "build_rate": 110, "running": 150,
           "platforms": ["Zapier", "Power Automate", "Make", "n8n"], "framework": "nist_ai_rmf"},
    "SG": {"name": "Singapore", "currency": "SGD", "symbol": "S$",
           "hourly_cost": 35, "build_rate": 90, "running": 120,
           "platforms": ["Power Automate", "Zapier", "Make", "n8n"], "framework": "sg_model_framework"},
    "IN": {"name": "India", "currency": "INR", "symbol": "₹",
           "hourly_cost": 600, "build_rate": 1800, "running": 3000,
           "platforms": ["Zoho Flow", "Power Automate", "n8n", "Zapier"], "framework": "nist_ai_rmf"},
    "AE": {"name": "United Arab Emirates", "currency": "AED", "symbol": "AED",
           "hourly_cost": 90, "build_rate": 250, "running": 400,
           "platforms": ["Power Automate", "Zapier", "Make", "n8n"], "framework": "nist_ai_rmf"},
    "JP": {"name": "Japan", "currency": "JPY", "symbol": "¥",
           "hourly_cost": 3500, "build_rate": 9000, "running": 15000,
           "platforms": ["Power Automate", "Zapier", "Make", "n8n"], "framework": "nist_ai_rmf"},
}

DEFAULT_REGION = "US"


def region(code: str) -> dict:
    if code not in REGIONS:
        raise KeyError(f"Unknown region '{code}'. Choose one of {', '.join(REGIONS)}")
    return REGIONS[code]


def settings_for(code: str, **overrides) -> dict:
    """Scoring settings with the market's defaults. Internal keys keep their v1 names."""
    r = region(code)
    s = {**DEFAULT_SETTINGS,
         "hourly_cost_eur": float(r["hourly_cost"]),
         "build_cost_per_hour_eur": float(r["build_rate"]),
         "running_cost_eur_per_month": float(r["running"]),
         "currency": r["currency"], "currency_symbol": r["symbol"], "region": code}
    s.update(overrides)
    return s


def money(value: float | None, code_or_symbol: str = "$") -> str:
    """'$ 12,400' – symbol from a region code or a symbol directly."""
    sym = REGIONS[code_or_symbol]["symbol"] if code_or_symbol in REGIONS else code_or_symbol
    if value is None or value != value:  # None or NaN
        return "–"
    return f"{sym} {value:,.0f}"


MONEY_COLUMNS = ["savings_eur_per_year", "net_savings_eur_per_year", "build_cost_eur"]


def export_backlog(scored, currency: str):
    """Scored table with currency-neutral column names for download (…_usd, …_gbp)."""
    cur = currency.lower()
    return scored.rename(columns={c: c.replace("eur", cur) for c in MONEY_COLUMNS if c in scored.columns})
