"""Customers never see each other's data – on SQLite and, when TEST_DATABASE_URL is set, on Postgres."""
import os
import uuid

import pandas as pd
import pytest

from nexymor_scope.billing import get_or_create_workspace
from nexymor_scope.storage import add_client, connect, delete_client, list_assessments, list_clients, load_assessment, save_assessment
from nexymor_scope.tracker import add_automation, list_automations, log_month, portfolio, roi_table, set_status

ROW = pd.DataFrame([{"process_name": "Invoices", "department": "Finance", "minutes_per_run": 5, "runs_per_month": 100,
                     "error_rate_pct": 5, "rule_based": 4, "data_digital": 3, "exceptions": 2, "systems_count": 2,
                     "input_type": "document"}])

TARGETS = ["sqlite"] + (["postgres"] if os.environ.get("TEST_DATABASE_URL") else [])


@pytest.fixture(params=TARGETS)
def con(request, tmp_path):
    if request.param == "sqlite":
        return connect(tmp_path / "t.db")
    return connect(os.environ["TEST_DATABASE_URL"])


def test_clients_and_assessments_are_private(con):
    a, b = f"anna-{uuid.uuid4().hex}@x.co", f"ben-{uuid.uuid4().hex}@y.co"
    ca = add_client(con, "Same Name GmbH", owner=a)
    cb = add_client(con, "Same Name GmbH", owner=b)          # same client name, different customers: allowed
    aid = save_assessment(con, ca, "Check", ROW, {"x": 1}, owner=a)
    assert list(list_clients(con, a)["name"]) == ["Same Name GmbH"]
    assert len(list_clients(con, b)) == 1 and list_clients(con, b).loc[0, "id"] == cb
    assert list_assessments(con, ca, b).empty                 # B cannot list A's assessments
    with pytest.raises(KeyError):
        load_assessment(con, aid, b)                          # ...or open one by id
    with pytest.raises(KeyError):
        save_assessment(con, ca, "Hijack", ROW, {}, owner=b)  # ...or write into A's client
    with pytest.raises(KeyError):
        delete_client(con, ca, b)                             # ...or delete it
    assert load_assessment(con, aid, a)[0].loc[0, "process_name"] == "Invoices"
    delete_client(con, ca, a)
    assert list_clients(con, a).empty and len(list_clients(con, b)) == 1


def test_tracked_automations_are_private(con):
    a, b = f"anna-{uuid.uuid4().hex}@x.co", f"ben-{uuid.uuid4().hex}@y.co"
    aid = add_automation(con, "Invoices", 6, 600, 40, build_cost=3000, owner=a)
    log_month(con, aid, "2027-01", 600, 1, owner=a)
    assert len(roi_table(con, aid, a)) == 1 and len(portfolio(con, owner=a)) == 1
    assert list_automations(con, owner=b).empty and portfolio(con, owner=b).empty
    for call in (lambda: roi_table(con, aid, b), lambda: log_month(con, aid, "2027-02", 1, 1, owner=b),
                 lambda: set_status(con, aid, "live", owner=b)):
        with pytest.raises(KeyError):
            call()


def test_workspaces_are_per_customer(con):
    a, b = f"anna-{uuid.uuid4().hex}@x.co", f"ben-{uuid.uuid4().hex}@y.co"
    assert get_or_create_workspace(con, owner=a)["id"] != get_or_create_workspace(con, owner=b)["id"]
    assert get_or_create_workspace(con, owner=a)["id"] == get_or_create_workspace(con, owner=a)["id"]
