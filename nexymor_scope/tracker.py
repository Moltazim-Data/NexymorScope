"""ROI tracker: did the automation really save what the assessment promised?

After go-live the consultant (or the client) logs one line per month: how many runs,
minutes per case now, errors. The tracker compares that with the baseline and the
plan, and shows realised savings, cumulative ROI and the payback month.
This is the part customers use every month, so it is the core of the subscription.
"""
from __future__ import annotations

from nexymor_scope.db import add_column_if_missing
from datetime import datetime, timezone

import pandas as pd

STATUSES = ["idea", "building", "live", "paused", "retired"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS automations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL DEFAULT '',
    client_id INTEGER REFERENCES clients(id) ON DELETE CASCADE,
    process_name TEXT NOT NULL,
    platform TEXT,
    status TEXT NOT NULL DEFAULT 'building',
    baseline_minutes_per_run REAL NOT NULL,
    baseline_runs_per_month REAL NOT NULL,
    baseline_error_rate_pct REAL NOT NULL DEFAULT 0,
    rework_minutes REAL NOT NULL DEFAULT 15,
    planned_savings_per_year REAL NOT NULL DEFAULT 0,
    build_cost REAL NOT NULL DEFAULT 0,
    running_cost_per_month REAL NOT NULL DEFAULT 0,
    hourly_cost REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'USD',
    go_live TEXT,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS measurements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    automation_id INTEGER NOT NULL REFERENCES automations(id) ON DELETE CASCADE,
    month TEXT NOT NULL,
    runs REAL NOT NULL,
    minutes_per_run_after REAL NOT NULL,
    errors REAL NOT NULL DEFAULT 0,
    UNIQUE (automation_id, month)
);
"""


def ensure_schema(con) -> None:
    con.executescript(SCHEMA)
    add_column_if_missing(con, "automations", "owner", "TEXT NOT NULL DEFAULT ''")


def _check(con, automation_id: int, owner: str):
    row = con.execute("SELECT * FROM automations WHERE id=? AND owner=?", (automation_id, owner)).fetchone()
    if row is None:
        raise KeyError(f"Automation {automation_id} not found")
    return row


def _check_month(month: str) -> str:
    try:
        datetime.strptime(month, "%Y-%m")
    except ValueError as exc:
        raise ValueError("Month must look like 2027-01") from exc
    return month


def add_automation(con, process_name: str, baseline_minutes_per_run: float, baseline_runs_per_month: float,
                   hourly_cost: float, *, client_id: int | None = None, platform: str = "",
                   baseline_error_rate_pct: float = 0, rework_minutes: float = 15,
                   planned_savings_per_year: float = 0, build_cost: float = 0,
                   running_cost_per_month: float = 0, currency: str = "USD",
                   status: str = "building", go_live: str | None = None, owner: str = "") -> int:
    if status not in STATUSES:
        raise ValueError(f"Status must be one of {STATUSES}")
    if min(baseline_minutes_per_run, baseline_runs_per_month, hourly_cost) <= 0:
        raise ValueError("Baseline minutes, runs and hourly cost must be above 0.")
    cur = con.execute(
        "INSERT INTO automations (owner, client_id, process_name, platform, status, baseline_minutes_per_run,"
        " baseline_runs_per_month, baseline_error_rate_pct, rework_minutes, planned_savings_per_year, build_cost,"
        " running_cost_per_month, hourly_cost, currency, go_live, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (owner, client_id, process_name, platform, status, baseline_minutes_per_run, baseline_runs_per_month,
         baseline_error_rate_pct, rework_minutes, planned_savings_per_year, build_cost, running_cost_per_month,
         hourly_cost, currency, go_live, datetime.now(timezone.utc).isoformat(timespec="seconds")))
    con.commit()
    return int(cur.lastrowid)


def add_from_scored_row(con, row: dict, settings: dict, *, client_id=None, platform="", owner: str = "") -> int:
    """Create a tracked automation straight from an assessment row."""
    return add_automation(
        con, row["process_name"], float(row["minutes_per_run"]), float(row["runs_per_month"]),
        float(settings["hourly_cost_eur"]), client_id=client_id, platform=platform,
        baseline_error_rate_pct=float(row["error_rate_pct"]), rework_minutes=float(settings["rework_minutes"]),
        planned_savings_per_year=float(row["savings_eur_per_year"]), build_cost=float(row["build_cost_eur"]),
        running_cost_per_month=float(settings["running_cost_eur_per_month"]),
        currency=settings.get("currency", "USD"), owner=owner)


def set_status(con, automation_id: int, status: str, go_live: str | None = None, owner: str = "") -> None:
    if status not in STATUSES:
        raise ValueError(f"Status must be one of {STATUSES}")
    _check(con, automation_id, owner)
    con.execute("UPDATE automations SET status=?, go_live=COALESCE(?, go_live) WHERE id=? AND owner=?",
                (status, go_live, automation_id, owner))
    con.commit()


def log_month(con, automation_id: int, month: str, runs: float, minutes_per_run_after: float,
              errors: float = 0, owner: str = "") -> None:
    """Insert or replace one month of measured data."""
    _check(con, automation_id, owner)
    if min(runs, minutes_per_run_after, errors) < 0:
        raise ValueError("Values cannot be negative.")
    con.execute("INSERT INTO measurements (automation_id, month, runs, minutes_per_run_after, errors)"
                " VALUES (?,?,?,?,?) ON CONFLICT(automation_id, month) DO UPDATE SET runs=excluded.runs,"
                " minutes_per_run_after=excluded.minutes_per_run_after, errors=excluded.errors",
                (automation_id, _check_month(month), runs, minutes_per_run_after, errors))
    con.commit()


def list_automations(con, client_id: int | None = None, owner: str = "") -> pd.DataFrame:
    sql = "SELECT * FROM automations WHERE owner=?" + (" AND client_id=?" if client_id is not None else "") + " ORDER BY id"
    rows = con.execute(sql, (owner, client_id) if client_id is not None else (owner,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows])


def roi_table(con, automation_id: int, owner: str = "") -> pd.DataFrame:
    """Month by month: hours and money saved, cumulative net value, plan realisation."""
    a = _check(con, automation_id, owner)
    m = pd.DataFrame([dict(r) for r in con.execute(
        "SELECT month, runs, minutes_per_run_after, errors FROM measurements WHERE automation_id=? ORDER BY month",
        (automation_id,)).fetchall()], columns=["month", "runs", "minutes_per_run_after", "errors"])
    if m.empty:
        return m
    base_errors = m["runs"] * a["baseline_error_rate_pct"] / 100
    m["hours_saved"] = (m["runs"] * (a["baseline_minutes_per_run"] - m["minutes_per_run_after"])
                        + (base_errors - m["errors"]) * a["rework_minutes"]) / 60
    m["value_saved"] = m["hours_saved"] * a["hourly_cost"]
    m["net_value"] = m["value_saved"] - a["running_cost_per_month"]
    m["cumulative_net"] = m["net_value"].cumsum() - a["build_cost"]
    planned_month = a["planned_savings_per_year"] / 12
    m["plan_realisation_pct"] = (m["value_saved"] / planned_month * 100) if planned_month > 0 else float("nan")
    return m.round({"hours_saved": 1, "value_saved": 0, "net_value": 0, "cumulative_net": 0, "plan_realisation_pct": 0})


def automation_kpis(con, automation_id: int, owner: str = "") -> dict:
    t = roi_table(con, automation_id, owner)
    a = _check(con, automation_id, owner)
    if t.empty:
        return {"months": 0, "hours_saved": 0.0, "value_saved": 0.0, "roi_pct": None,
                "paid_back_in": None, "avg_realisation_pct": None, "currency": a["currency"]}
    paid = t.index[t["cumulative_net"] >= 0]
    net_total = float(t["net_value"].sum())
    return {
        "months": int(len(t)),
        "hours_saved": round(float(t["hours_saved"].sum()), 1),
        "value_saved": round(float(t["value_saved"].sum()), 0),
        "net_after_build": round(net_total - a["build_cost"], 0),
        "roi_pct": round((net_total - a["build_cost"]) / a["build_cost"] * 100, 0) if a["build_cost"] else None,
        "paid_back_in": t.loc[paid[0], "month"] if len(paid) else None,
        "avg_realisation_pct": round(float(t["plan_realisation_pct"].mean()), 0)
        if t["plan_realisation_pct"].notna().any() else None,
        "currency": a["currency"],
    }


def portfolio(con, client_id: int | None = None, owner: str = "") -> pd.DataFrame:
    """One line per automation – the monthly report a consultant sends to the client."""
    autos = list_automations(con, client_id, owner)
    rows = []
    for a in autos.itertuples():
        k = automation_kpis(con, a.id, owner)
        rows.append({"id": a.id, "process_name": a.process_name, "platform": a.platform, "status": a.status,
                     "months_tracked": k["months"], "hours_saved": k["hours_saved"],
                     "value_saved": k["value_saved"], "roi_pct": k["roi_pct"],
                     "paid_back_in": k["paid_back_in"], "plan_realisation_pct": k["avg_realisation_pct"],
                     "currency": k["currency"]})
    return pd.DataFrame(rows)
