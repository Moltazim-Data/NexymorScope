"""Plans, limits and recurring payments (Stripe subscriptions).

- PLANS / PRICES: what each plan includes and costs, monthly or yearly, in 9 currencies.
- can() / within_limit(): feature gating used by the app pages.
- StripeBilling: creates Checkout sessions in subscription mode, opens the customer
  portal and turns webhook events into the workspace's plan.

Stripe prices are found by lookup key, e.g. `nxs_solo_month_usd`, so no price IDs
live in the code. scripts/stripe_setup.py creates the products and prices in TEST mode.
Prices are proposals to validate with real customers.
"""
from __future__ import annotations

import os
from nexymor_scope.db import add_column_if_missing
from datetime import datetime, timezone

PLAN_ORDER = ["free", "starter", "solo", "team", "agency"]

PLANS = {
    "free":   {"label": "Free", "seats": 1, "clients": 1, "processes": 10, "ai_runs": 5,
               "features": {"assessment", "pdf_report"}},
    "starter": {"label": "Starter", "seats": 1, "clients": 5, "processes": 200, "ai_runs": 50,
                "features": {"assessment", "pdf_report", "discovery_ai"}},
    "solo":   {"label": "Solo", "seats": 1, "clients": 25, "processes": 500, "ai_runs": 200,
               "features": {"assessment", "pdf_report", "discovery_ai", "blueprints", "roi_tracker",
                            "compliance", "white_label"}},
    "team":   {"label": "Team", "seats": 5, "clients": 100, "processes": 5000, "ai_runs": 1000,
               "features": {"assessment", "pdf_report", "discovery_ai", "blueprints", "roi_tracker",
                            "compliance", "white_label", "shared_workspace", "client_portal"}},
    "agency": {"label": "Agency", "seats": 20, "clients": None, "processes": None, "ai_runs": 5000,
               "features": {"assessment", "pdf_report", "discovery_ai", "blueprints", "roi_tracker",
                            "compliance", "white_label", "shared_workspace", "client_portal",
                            "custom_domain", "api_access"}},
}

# launch prices, monthly, per currency (yearly = 10 x monthly = 2 months free)
# start cheap, raise for NEW customers later; founders keep their price (FOUNDER code, 50% off for life)
PRICES = {
    "USD": {"starter": 19, "solo": 39, "team": 99, "agency": 249},
    "GBP": {"starter": 15, "solo": 32, "team": 79, "agency": 199},
    "EUR": {"starter": 17, "solo": 35, "team": 89, "agency": 225},
    "CAD": {"starter": 25, "solo": 52, "team": 135, "agency": 339},
    "AUD": {"starter": 29, "solo": 59, "team": 149, "agency": 379},
    "SGD": {"starter": 25, "solo": 52, "team": 135, "agency": 335},
    "AED": {"starter": 69, "solo": 145, "team": 365, "agency": 915},
    "INR": {"starter": 799, "solo": 1699, "team": 4499, "agency": 10999},   # purchasing-power price
    "JPY": {"starter": 2900, "solo": 5900, "team": 14900, "agency": 37000},
}
ONE_OFF_REPORT = {"USD": 99, "GBP": 79, "EUR": 89}  # self-service SME report, paid once
FOUNDER = {"code": "FOUNDER", "percent_off": 50, "max_customers": 20}
INTERVALS = ["month", "year"]
YEARLY_MONTHS = 10
TRIAL_DAYS = 14

FEATURE_LABELS = {
    "assessment": "Process scoring & backlog", "pdf_report": "PDF report",
    "discovery_ai": "AI process discovery", "blueprints": "Build blueprints (6 platforms)",
    "roi_tracker": "Monthly ROI tracker", "compliance": "AI governance register",
    "white_label": "White-label reports (your logo)", "shared_workspace": "Shared team workspace",
    "client_portal": "Client read-only portal", "custom_domain": "Custom domain", "api_access": "API access",
}


def price(plan: str, currency: str = "USD", interval: str = "month") -> int:
    if plan == "free":
        return 0
    if currency not in PRICES or plan not in PRICES[currency]:
        raise KeyError(f"No price for {plan} in {currency}")
    if interval not in INTERVALS:
        raise ValueError(f"Interval must be one of {INTERVALS}")
    monthly = PRICES[currency][plan]
    return monthly * YEARLY_MONTHS if interval == "year" else monthly


def lookup_key(plan: str, interval: str, currency: str) -> str:
    return f"nxs_{plan}_{interval}_{currency.lower()}"


def parse_lookup_key(key: str) -> tuple[str, str, str] | None:
    parts = (key or "").split("_")
    if len(parts) == 4 and parts[0] == "nxs" and parts[1] in PLANS and parts[2] in INTERVALS:
        return parts[1], parts[2], parts[3].upper()
    return None


def can(plan: str, feature: str) -> bool:
    return feature in PLANS.get(plan, PLANS["free"])["features"]


def within_limit(plan: str, key: str, used: int) -> bool:
    limit = PLANS.get(plan, PLANS["free"])[key]
    return limit is None or used < limit


def cheapest_plan_with(feature: str) -> str:
    return next(p for p in PLAN_ORDER if can(p, feature))


def pricing_table(currency: str = "USD") -> list[dict]:
    rows = []
    for p in PLAN_ORDER:
        rows.append({"plan": PLANS[p]["label"], "monthly": price(p, currency, "month"),
                     "yearly": price(p, currency, "year"), "seats": PLANS[p]["seats"],
                     "clients": str(PLANS[p]["clients"] or "unlimited"),
                     "features": ", ".join(FEATURE_LABELS[f] for f in sorted(PLANS[p]["features"],
                                                                             key=list(FEATURE_LABELS).index))})
    return rows


# ---------- workspace plan storage ----------
WORKSPACE_SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    region TEXT NOT NULL DEFAULT 'US',
    plan TEXT NOT NULL DEFAULT 'free',
    billing_customer_id TEXT,
    subscription_id TEXT,
    subscription_status TEXT,
    updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def ensure_workspace_schema(con) -> None:
    con.executescript(WORKSPACE_SCHEMA)
    add_column_if_missing(con, "workspaces", "owner", "TEXT NOT NULL DEFAULT ''")


def get_or_create_workspace(con, name: str = "My workspace", region: str = "US", owner: str = "") -> dict:
    ensure_workspace_schema(con)
    sql = "SELECT * FROM workspaces WHERE owner=? ORDER BY id LIMIT 1"
    row = con.execute(sql, (owner,)).fetchone()
    if row is None:
        con.execute("INSERT INTO workspaces (owner, name, region, updated_at) VALUES (?,?,?,?)",
                    (owner, name, region, _now()))
        con.commit()
        row = con.execute(sql, (owner,)).fetchone()
    return dict(row)


def set_plan(con, workspace_id: int, plan: str, status: str, customer_id: str | None = None,
             subscription_id: str | None = None) -> None:
    ensure_workspace_schema(con)
    con.execute("UPDATE workspaces SET plan=?, subscription_status=?, billing_customer_id=COALESCE(?, billing_customer_id),"
                " subscription_id=COALESCE(?, subscription_id), updated_at=? WHERE id=?",
                (plan, status, customer_id, subscription_id, _now(), workspace_id))
    con.commit()


ACTIVE = {"active", "trialing"}


def apply_event(con, event: dict) -> str:
    """Turn one billing event into the workspace plan. Returns what happened (for logs and tests)."""
    etype = event.get("type", "")
    obj = event.get("data", {}).get("object", {})
    if etype == "checkout.session.completed":
        ws = int(obj.get("client_reference_id") or 0)
        plan = (obj.get("metadata") or {}).get("plan", "solo")
        set_plan(con, ws, plan, "active", obj.get("customer"), obj.get("subscription"))
        return f"workspace {ws} -> {plan}"
    if etype in ("customer.subscription.updated", "customer.subscription.created", "customer.subscription.deleted"):
        row = con.execute("SELECT id FROM workspaces WHERE subscription_id=? OR billing_customer_id=?",
                          (obj.get("id"), obj.get("customer"))).fetchone()
        if row is None:
            return "ignored: unknown subscription"
        items = obj.get("items", {}).get("data", [])
        parsed = parse_lookup_key(items[0].get("price", {}).get("lookup_key", "")) if items else None
        status = obj.get("status", "canceled")
        plan = parsed[0] if parsed and status in ACTIVE and etype != "customer.subscription.deleted" else "free"
        set_plan(con, row["id"], plan, "canceled" if etype.endswith("deleted") else status,
                 obj.get("customer"), obj.get("id"))
        return f"workspace {row['id']} -> {plan} ({status})"
    if etype == "invoice.payment_failed":
        con.execute("UPDATE workspaces SET subscription_status='past_due', updated_at=? WHERE billing_customer_id=?",
                    (_now(), obj.get("customer")))
        con.commit()
        return "payment failed -> past_due"
    return f"ignored: {etype}"


class StripeBilling:
    """Thin wrapper so the app never talks to Stripe directly. `stripe_module` is injectable for tests."""

    def __init__(self, stripe_module=None, api_key: str | None = None):
        if stripe_module is None:
            import stripe as stripe_module  # optional dependency
        self.stripe = stripe_module
        self.stripe.api_key = api_key or os.environ.get("STRIPE_SECRET_KEY")
        if not self.stripe.api_key:
            raise RuntimeError("STRIPE_SECRET_KEY is not set (use a test key: sk_test_…)")

    def price_id(self, plan: str, interval: str, currency: str) -> str:
        key = lookup_key(plan, interval, currency)
        found = self.stripe.Price.list(lookup_keys=[key], active=True, limit=1)
        if not found.data:
            raise LookupError(f"No Stripe price with lookup key {key}. Run scripts/stripe_setup.py first.")
        return found.data[0].id

    def checkout_url(self, workspace_id: int, plan: str, interval: str, currency: str,
                     success_url: str, cancel_url: str, email: str | None = None) -> str:
        if plan == "free":
            raise ValueError("The free plan needs no checkout.")
        session = self.stripe.checkout.Session.create(
            mode="subscription",
            line_items=[{"price": self.price_id(plan, interval, currency), "quantity": 1}],
            client_reference_id=str(workspace_id),
            customer_email=email,
            metadata={"plan": plan, "interval": interval},
            subscription_data={"trial_period_days": TRIAL_DAYS, "metadata": {"plan": plan}},
            allow_promotion_codes=True,
            automatic_tax={"enabled": os.environ.get("STRIPE_AUTOMATIC_TAX", "0") == "1"},  # needs Stripe Tax
            billing_address_collection="required",
            success_url=success_url, cancel_url=cancel_url)
        return session.url

    def portal_url(self, customer_id: str, return_url: str) -> str:
        return self.stripe.billing_portal.Session.create(customer=customer_id, return_url=return_url).url

    def handle_webhook(self, con, payload: bytes, signature: str, secret: str | None = None) -> str:
        event = self.stripe.Webhook.construct_event(payload, signature,
                                                    secret or os.environ["STRIPE_WEBHOOK_SECRET"])
        return apply_event(con, event if isinstance(event, dict) else event.to_dict())
