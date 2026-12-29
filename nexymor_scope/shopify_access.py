"""Sell app access through Shopify: sign in with email + order number.

How it works
- Each plan is a Shopify product variant with a SKU like NXS-SOLO-M (monthly) or NXS-TEAM-Y (yearly).
- A subscription app on Shopify charges the customer every month or year; every charge creates a paid order.
- In the app the customer signs in with the email and an order number from their confirmation email.
- The app asks the Shopify Admin API for that customer's paid Nexymor orders and finds the plan that is
  still paid: order date + 31 days (monthly) or + 366 days (yearly), plus a 3-day grace period.
- Cancelled -> no new order -> access ends by itself. No webhook server, no extra database.

Secrets (Streamlit -> Settings -> Secrets, never in the code):
    SHOPIFY_STORE = "your-store.myshopify.com"
    SHOPIFY_ADMIN_TOKEN = "shpat_..."      # custom app with read_orders
    SHOPIFY_API_VERSION = "2026-10"        # optional
"""
from __future__ import annotations

import json
import os
import urllib.request
from datetime import datetime, timedelta, timezone

from nexymor_scope.billing import PLAN_ORDER

SKU_PREFIX = "NXS-"
INTERVAL_DAYS = {"M": 31, "Y": 366}
GRACE_DAYS = 3

ORDERS_QUERY = """
query NexymorOrders($q: String!) {
  orders(first: 50, query: $q, sortKey: CREATED_AT, reverse: true) {
    nodes {
      name
      email
      createdAt
      displayFinancialStatus
      lineItems(first: 20) { nodes { sku } }
    }
  }
}
"""
PAID = {"PAID", "PARTIALLY_REFUNDED"}


def parse_sku(sku: str | None) -> tuple[str, str] | None:
    """'NXS-SOLO-M' -> ('solo', 'M'). Anything else -> None."""
    parts = (sku or "").upper().split("-")
    if len(parts) == 3 and parts[0] + "-" == SKU_PREFIX and parts[1].lower() in PLAN_ORDER and parts[2] in INTERVAL_DAYS:
        return parts[1].lower(), parts[2]
    return None


def _norm_order(name: str) -> str:
    return "#" + str(name).strip().lstrip("#")


def _setting(key: str, default: str | None = None) -> str | None:
    value = os.environ.get(key)
    if value:
        return value
    try:  # Streamlit secrets, when running inside Streamlit
        import streamlit as st
        return st.secrets.get(key, default)
    except Exception:
        return default


def shopify_graphql(query: str, variables: dict) -> dict:
    """Call the Shopify Admin GraphQL API with the token from the secrets."""
    store, token = _setting("SHOPIFY_STORE"), _setting("SHOPIFY_ADMIN_TOKEN")
    if not store or not token:
        raise RuntimeError("Shopify is not connected (SHOPIFY_STORE / SHOPIFY_ADMIN_TOKEN missing).")
    version = _setting("SHOPIFY_API_VERSION", "2026-10")
    req = urllib.request.Request(
        f"https://{store}/admin/api/{version}/graphql.json",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Content-Type": "application/json", "X-Shopify-Access-Token": token}, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        data = json.loads(resp.read())
    if data.get("errors"):
        raise RuntimeError(f"Shopify error: {data['errors']}")
    return data["data"]


def access_from_orders(orders: list[dict], email: str, order_number: str, now: datetime | None = None) -> dict:
    """Pure logic, easy to test. Returns {'ok', 'plan', 'paid_until', 'reason'}."""
    now = now or datetime.now(timezone.utc)
    email = email.strip().lower()
    mine = [o for o in orders if (o.get("email") or "").lower() == email]
    if not any(_norm_order(o["name"]) == _norm_order(order_number) for o in mine):
        return {"ok": False, "plan": "free", "paid_until": None,
                "reason": "Email and order number do not match."}
    best_plan, best_until = None, None
    for o in mine:
        if o.get("displayFinancialStatus") not in PAID:
            continue
        created = datetime.fromisoformat(o["createdAt"].replace("Z", "+00:00"))
        for item in o.get("lineItems", {}).get("nodes", []):
            parsed = parse_sku(item.get("sku"))
            if not parsed:
                continue
            plan, interval = parsed
            until = created + timedelta(days=INTERVAL_DAYS[interval] + GRACE_DAYS)
            if until < now:
                continue
            better = best_plan is None or PLAN_ORDER.index(plan) > PLAN_ORDER.index(best_plan) or \
                (plan == best_plan and until > best_until)
            if better:
                best_plan, best_until = plan, until
    if best_plan is None:
        return {"ok": False, "plan": "free", "paid_until": None,
                "reason": "No active Nexymor Scope plan on this email. It may have ended or been cancelled."}
    return {"ok": True, "plan": best_plan, "paid_until": best_until.date().isoformat(), "reason": "",
            "email": email}


def check_access(email: str, order_number: str, fetch=shopify_graphql, now: datetime | None = None) -> dict:
    """Ask Shopify for this customer's paid orders and work out the active plan."""
    if "@" not in email or not order_number.strip():
        return {"ok": False, "plan": "free", "paid_until": None, "reason": "Enter your email and order number."}
    safe = email.strip().replace('"', "")
    data = fetch(ORDERS_QUERY, {"q": f'email:"{safe}"'})
    return access_from_orders(data["orders"]["nodes"], email, order_number, now)
