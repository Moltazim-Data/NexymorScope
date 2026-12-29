"""Tests for v3: markets, AI discovery, blueprints, ROI tracker, billing, compliance."""
import json
import sqlite3
from types import SimpleNamespace

import pandas as pd
import pytest

from nexymor_scope import billing
from nexymor_scope.blueprints import PLATFORMS, RECIPES, build_blueprint, recommend_platform
from nexymor_scope.compliance import FRAMEWORKS, framework_readiness
from nexymor_scope.discovery import discover, extract_processes_rules, redact
from nexymor_scope.regions import REGIONS, export_backlog, money, settings_for
from nexymor_scope.report_pdf import build_pdf_report
from nexymor_scope.scoring import REQUIRED_COLUMNS, score_processes
from nexymor_scope.storage import connect
from nexymor_scope.tracker import add_automation, add_from_scored_row, automation_kpis, log_month, portfolio, roi_table

SAMPLE = pd.read_csv("data/sample_processes.csv")
NOTES = """- Every day our office manager types about 40 supplier invoices from PDF into Xero, about 5 minutes each.
- Holiday requests come by email, around 30 per month; HR copies them into an Excel sheet (3 min each).
- We are a friendly team."""


# ---------- markets ----------
def test_every_region_scores_in_its_currency():
    for code in REGIONS:
        s = settings_for(code)
        scored = score_processes(SAMPLE, s)
        assert scored["savings_eur_per_year"].sum() > 0
        assert s["currency"] == REGIONS[code]["currency"]


def test_export_uses_currency_column_names_and_money_format():
    out = export_backlog(score_processes(SAMPLE, settings_for("UK")), "GBP")
    assert "savings_gbp_per_year" in out.columns and "savings_eur_per_year" not in out.columns
    assert money(12400, "US") == "$ 12,400" and money(float("nan"), "£") == "–"


def test_pdf_report_in_dollars():
    pdf = build_pdf_report(score_processes(SAMPLE, settings_for("US")), settings_for("US"), "en")
    assert pdf[:4] == b"%PDF" and len(pdf) > 10000


# ---------- discovery ----------
def test_redact_removes_personal_data():
    text = redact("anna@firma.com, +43 660 1234567, AT61 1904 3002 3457 3201, card 4111 1111 1111 1111")
    for secret in ["anna@", "660", "AT61", "4111"]:
        assert secret not in text


def test_rule_engine_finds_recurring_processes_only():
    df = extract_processes_rules(NOTES)
    assert len(df) == 2
    inv = df.iloc[0]
    assert inv["input_type"] == "document" and inv["department"] == "Finance"
    assert inv["minutes_per_run"] == 5 and inv["runs_per_month"] == 840  # 40 a day x 21 days
    assert df.iloc[1]["input_type"] == "email" and df.iloc[1]["runs_per_month"] == 30
    score_processes(df[REQUIRED_COLUMNS])  # output is valid scoring input


class FakeAI:
    def __init__(self, answer):
        self.answer, self.prompts = answer, []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **kw):
        self.prompts.append(kw["messages"][0]["content"])
        return SimpleNamespace(content=[SimpleNamespace(type="text", text=self.answer)])


def test_ai_engine_validates_rows_and_never_sees_personal_data():
    good = {"process_name": "Invoice entry", "department": "Finance", "minutes_per_run": 5, "runs_per_month": 800,
            "error_rate_pct": 6, "rule_based": 4, "data_digital": 3, "exceptions": 2, "systems_count": 2,
            "input_type": "document", "confidence": 0.9, "evidence": "..."}
    bad = {**good, "process_name": "Broken", "rule_based": 9}
    fake = FakeAI("Here you go:\n" + json.dumps([good, bad]))
    df, engine = discover(NOTES + "\nmail: boss@corp.com", client=fake)
    assert engine == "ai" and list(df["process_name"]) == ["Invoice entry"]
    assert "boss@corp.com" not in fake.prompts[0]


def test_ai_engine_falls_back_to_rules_on_bad_json():
    df, engine = discover(NOTES, client=FakeAI("sorry, no JSON"))
    assert engine == "rules" and len(df) == 2


# ---------- blueprints ----------
@pytest.mark.parametrize("platform", PLATFORMS)
@pytest.mark.parametrize("input_type", list(RECIPES))
def test_blueprint_for_every_platform_and_input(platform, input_type):
    bp = build_blueprint({"process_name": "X", "input_type": input_type, "feasibility_score": 70}, platform)
    assert bp["steps"] and all(s["build_with"] for s in bp["steps"])
    if input_type == "desktop_app" and platform in ("Zapier", "Make", "n8n", "Zoho Flow"):
        assert bp["warnings"]


def test_platform_recommendation():
    assert recommend_platform("email", "Microsoft 365") == "Power Automate"
    assert recommend_platform("email", "Self-hosted / open source") == "n8n"
    assert recommend_platform("desktop_app", "Google Workspace") == "UiPath"
    assert recommend_platform("form", "Not sure", ["Zapier", "Make"]) == "Zapier"


# ---------- ROI tracker ----------
def test_roi_tracker_math(tmp_path):
    con = connect(tmp_path / "t.db")
    aid = add_automation(con, "Invoices", baseline_minutes_per_run=6, baseline_runs_per_month=600, hourly_cost=40,
                         baseline_error_rate_pct=5, rework_minutes=12, planned_savings_per_year=24000,
                         build_cost=3000, running_cost_per_month=100)
    log_month(con, aid, "2027-01", runs=600, minutes_per_run_after=1, errors=6)
    log_month(con, aid, "2027-02", runs=600, minutes_per_run_after=1, errors=6)
    t = roi_table(con, aid)
    # (600 x 5 min + (30 - 6) errors x 12 min) / 60 = 54.8 h -> 2,192 per month
    assert t.loc[0, "hours_saved"] == 54.8 and t.loc[0, "value_saved"] == 2192
    assert t.loc[1, "cumulative_net"] == 2 * (2192 - 100) - 3000
    k = automation_kpis(con, aid)
    assert k["paid_back_in"] == "2027-02" and k["avg_realisation_pct"] == 110
    log_month(con, aid, "2027-02", runs=300, minutes_per_run_after=1, errors=0)  # correction replaces the month
    assert len(roi_table(con, aid)) == 2
    with pytest.raises(ValueError):
        log_month(con, aid, "Feb 2027", 1, 1)


def test_tracker_from_assessment_row(tmp_path):
    con = connect(tmp_path / "t.db")
    s = settings_for("UK")
    row = score_processes(SAMPLE, s).iloc[0].to_dict()
    aid = add_from_scored_row(con, row, s, platform="Power Automate")
    assert portfolio(con).loc[0, "currency"] == "GBP"
    assert automation_kpis(con, aid)["months"] == 0


# ---------- billing ----------
def test_prices_and_gates():
    assert billing.price("solo", "USD") == 39 and billing.price("solo", "USD", "year") == 390
    assert billing.price("starter", "USD") == 19 and billing.cheapest_plan_with("discovery_ai") == "starter"
    assert billing.price("free", "INR") == 0
    assert all(set(v) == {"starter", "solo", "team", "agency"} for v in billing.PRICES.values())
    assert not billing.can("free", "roi_tracker") and billing.can("solo", "roi_tracker")
    assert billing.cheapest_plan_with("client_portal") == "team"
    assert billing.within_limit("free", "clients", 0) and not billing.within_limit("free", "clients", 1)
    assert billing.within_limit("agency", "clients", 10**6)
    assert billing.parse_lookup_key(billing.lookup_key("team", "year", "GBP")) == ("team", "year", "GBP")


def _sub_event(etype, status, key="nxs_team_month_usd"):
    return {"type": etype, "data": {"object": {"id": "sub_1", "customer": "cus_1", "status": status,
                                               "items": {"data": [{"price": {"lookup_key": key}}]}}}}


def test_webhook_events_change_the_plan(tmp_path):
    con = connect(tmp_path / "t.db")
    ws = billing.get_or_create_workspace(con)
    assert ws["plan"] == "free"
    billing.apply_event(con, {"type": "checkout.session.completed", "data": {"object": {
        "client_reference_id": str(ws["id"]), "customer": "cus_1", "subscription": "sub_1",
        "metadata": {"plan": "solo"}}}})
    plan = lambda: billing.get_or_create_workspace(con)["plan"]  # noqa: E731
    assert plan() == "solo"
    billing.apply_event(con, _sub_event("customer.subscription.updated", "active"))
    assert plan() == "team"
    billing.apply_event(con, {"type": "invoice.payment_failed", "data": {"object": {"customer": "cus_1"}}})
    assert billing.get_or_create_workspace(con)["subscription_status"] == "past_due"
    billing.apply_event(con, _sub_event("customer.subscription.deleted", "canceled"))
    assert plan() == "free"
    assert billing.apply_event(con, {"type": "something.else"}).startswith("ignored")


class FakeStripe:
    api_key = None

    def __init__(self):
        self.created = {}
        self.Price = SimpleNamespace(list=lambda **kw: SimpleNamespace(
            data=[SimpleNamespace(id="price_123")] if kw["lookup_keys"] == ["nxs_solo_month_gbp"] else []))
        self.checkout = SimpleNamespace(Session=SimpleNamespace(create=self._session))
        self.billing_portal = SimpleNamespace(Session=SimpleNamespace(
            create=lambda **kw: SimpleNamespace(url="https://billing.example/portal")))
        self.Webhook = SimpleNamespace(construct_event=lambda payload, sig, secret: json.loads(payload))

    def _session(self, **kw):
        self.created = kw
        return SimpleNamespace(url="https://checkout.example/s")


def test_stripe_checkout_portal_and_webhook(tmp_path):
    fake = FakeStripe()
    sb = billing.StripeBilling(stripe_module=fake, api_key="sk_test_x")
    url = sb.checkout_url(7, "solo", "month", "GBP", "https://app/ok", "https://app/no", "a@b.co")
    assert url == "https://checkout.example/s"
    assert fake.created["mode"] == "subscription" and fake.created["client_reference_id"] == "7"
    assert fake.created["line_items"][0]["price"] == "price_123"
    assert fake.created["subscription_data"]["trial_period_days"] == 14
    with pytest.raises(LookupError):
        sb.checkout_url(7, "agency", "year", "JPY", "a", "b")
    assert sb.portal_url("cus_1", "https://app").endswith("/portal")
    con = connect(tmp_path / "t.db")
    ws = billing.get_or_create_workspace(con)
    event = {"type": "checkout.session.completed", "data": {"object": {
        "client_reference_id": str(ws["id"]), "customer": "cus_9", "subscription": "sub_9", "metadata": {"plan": "agency"}}}}
    assert "agency" in sb.handle_webhook(con, json.dumps(event).encode(), "sig", secret="whsec_x")


# ---------- compliance ----------
@pytest.mark.parametrize("fw", list(FRAMEWORKS))
def test_every_framework_scores(fw):
    n = len(FRAMEWORKS[fw]["items"])
    half = [i % 2 == 0 for i in range(n)]
    r = framework_readiness(fw, half)
    assert 0 < r["score"] < 100 and len(r["open"]) == n - sum(half)
    with pytest.raises(ValueError):
        framework_readiness(fw, [True])


def test_every_region_maps_to_a_framework():
    assert all(r["framework"] in FRAMEWORKS for r in REGIONS.values())
