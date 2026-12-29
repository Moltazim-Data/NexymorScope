import pandas as pd
import pytest

from nexymor_scope.ai_plan import fallback_plan, facts_from_row, generate_plan
from nexymor_scope.ai_register import CHECKLIST, empty_trainings, readiness, register_markdown
from nexymor_scope.interview import answers_to_row
from nexymor_scope.scoring import score_processes
from nexymor_scope.storage import (add_client, connect, delete_client, list_assessments, list_clients,
                                    load_assessment, save_assessment)

ANSWERS = {"process_name": "Invoices", "department": "Finance", "minutes_per_run": 10,
           "frequency": "daily", "volume": 5, "error_rate_pct": 6,
           "rules": "mostly the same, few decisions", "data": "in emails or PDFs",
           "exceptions": "sometimes", "systems_count": 3, "input": "documents / invoices / PDFs"}


# ---------- interview ----------
def test_interview_maps_answers_to_numbers():
    row = answers_to_row(ANSWERS)
    assert row["runs_per_month"] == 21 * 5
    assert row["rule_based"] == 4 and row["data_digital"] == 3 and row["exceptions"] == 3
    assert row["input_type"] == "document"
    assert score_processes(pd.DataFrame([row])).loc[0, "hours_per_month"] == 17.5  # 10 min x 105 / 60


@pytest.mark.parametrize("change", [{"frequency": "yearly"}, {"minutes_per_run": 0},
                                    {"error_rate_pct": 150}, {"process_name": " "}])
def test_interview_rejects_bad_answers(change):
    with pytest.raises(ValueError):
        answers_to_row({**ANSWERS, **change})


# ---------- storage ----------
def test_storage_round_trip(tmp_path):
    con = connect(tmp_path / "t.db")
    cid = add_client(con, "Café Muster GmbH", "Gastronomy", 12, "Wien")
    df = pd.DataFrame([answers_to_row(ANSWERS)])
    aid = save_assessment(con, cid, "First check", df, {"hourly_cost_eur": 40})
    loaded, settings, meta = load_assessment(con, aid)
    assert loaded.loc[0, "process_name"] == "Invoices"
    assert settings["hourly_cost_eur"] == 40 and meta["status"] == "draft"
    save_assessment(con, cid, "First check v2", df, {}, "delivered", aid)
    assert list_assessments(con, cid).loc[0, "status"] == "delivered"
    assert list_clients(con).loc[0, "assessments"] == 1


def test_storage_validation_and_delete(tmp_path):
    con = connect(tmp_path / "t.db")
    with pytest.raises(ValueError):
        add_client(con, "  ")
    cid = add_client(con, "A")
    save_assessment(con, cid, "x", pd.DataFrame([answers_to_row(ANSWERS)]), {})
    delete_client(con, cid)
    assert list_clients(con).empty
    assert con.execute("SELECT COUNT(*) FROM assessments").fetchone()[0] == 0  # cascade


# ---------- AI plan ----------
def scored_row():
    return score_processes(pd.DataFrame([answers_to_row(ANSWERS)])).iloc[0].to_dict()


def test_plan_without_key_uses_rules(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    text, source = generate_plan(scored_row())
    assert source == "rules" and "Invoices" in text and "AI register" in text


def test_plan_keeps_calculated_numbers():
    row = scored_row()
    text = fallback_plan(facts_from_row(row))
    assert str(row["savings_eur_per_year"]) in text


class FakeBlock:
    type = "text"
    text = "1) Goal: test plan"


class FakeClient:
    class messages:
        @staticmethod
        def create(**kwargs):
            assert "never invent" in kwargs["system"]
            return type("Msg", (), {"content": [FakeBlock()]})()


def test_plan_with_fake_ai_client():
    text, source = generate_plan(scored_row(), client=FakeClient())
    assert source == "ai" and text.startswith("1) Goal")


# ---------- AI register ----------
def test_register_readiness_and_gaps():
    tools = pd.DataFrame([{"tool": "ChatGPT", "purpose": "texts", "department": "Sales",
                           "personal_data": "no", "owner": "", "approved": False}])
    res = readiness(tools, empty_trainings(), [True, False, False, False, False, False])
    assert res["score"] == round(100 / len(CHECKLIST))
    assert any("not approved" in g for g in res["gaps"]) and any("owner" in g for g in res["gaps"])
    assert "ChatGPT" in register_markdown("X GmbH", tools, empty_trainings(), res)
