from datetime import datetime, timezone

from nexymor_scope.shopify_access import access_from_orders, check_access, parse_sku

NOW = datetime(2027, 2, 10, tzinfo=timezone.utc)


def order(name, created, sku, status="PAID", email="anna@shop.co"):
    return {"name": name, "email": email, "createdAt": created, "displayFinancialStatus": status,
            "lineItems": {"nodes": [{"sku": sku}]}}


def test_parse_sku():
    assert parse_sku("NXS-SOLO-M") == ("solo", "M") and parse_sku("nxs-team-y") == ("team", "Y")
    assert parse_sku("TSHIRT-RED") is None and parse_sku("NXS-GOLD-M") is None and parse_sku(None) is None


def test_monthly_plan_active_then_expired():
    orders = [order("#1001", "2027-01-20T10:00:00Z", "NXS-SOLO-M")]
    r = access_from_orders(orders, "Anna@Shop.co", "1001", NOW)
    assert r["ok"] and r["plan"] == "solo" and r["paid_until"] == "2027-02-23"
    late = access_from_orders(orders, "anna@shop.co", "#1001", datetime(2027, 3, 1, tzinfo=timezone.utc))
    assert not late["ok"] and late["plan"] == "free"


def test_renewal_order_extends_and_old_order_number_still_signs_in():
    orders = [order("#1100", "2027-02-01T10:00:00Z", "NXS-SOLO-M"),
              order("#1001", "2026-12-28T10:00:00Z", "NXS-SOLO-M")]
    r = access_from_orders(orders, "anna@shop.co", "#1001", NOW)
    assert r["ok"] and r["paid_until"] == "2027-03-07"


def test_highest_active_plan_wins_and_refunds_do_not_count():
    orders = [order("#1200", "2027-02-05T10:00:00Z", "NXS-AGENCY-M", status="REFUNDED"),
              order("#1150", "2027-02-01T10:00:00Z", "NXS-TEAM-M"),
              order("#1001", "2026-09-01T10:00:00Z", "NXS-STARTER-Y")]
    r = access_from_orders(orders, "anna@shop.co", "#1001", NOW)
    assert r["plan"] == "team"


def test_wrong_email_or_order_is_refused():
    orders = [order("#1001", "2027-02-01T10:00:00Z", "NXS-SOLO-M", email="other@x.com")]
    assert not access_from_orders(orders, "anna@shop.co", "#1001", NOW)["ok"]
    assert not access_from_orders([order("#1001", "2027-02-01T10:00:00Z", "NXS-SOLO-M")],
                                  "anna@shop.co", "#9999", NOW)["ok"]


def test_check_access_sends_email_query_and_validates_input():
    seen = {}

    def fake(query, variables):
        seen.update(variables)
        return {"orders": {"nodes": [order("#1001", "2027-02-01T10:00:00Z", "NXS-STARTER-M")]}}

    assert check_access("anna@shop.co", "#1001", fetch=fake, now=NOW)["plan"] == "starter"
    assert seen["q"] == 'email:"anna@shop.co"'
    assert not check_access("not-an-email", "#1", fetch=fake)["ok"]
