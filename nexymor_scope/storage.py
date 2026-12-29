"""Consultant workspace: clients and their saved process assessments.

Every row belongs to an `owner` (the signed-in customer's email). Every read and
write filters by owner, so one customer never sees another customer's data.
Runs on SQLite (local, tests) or Postgres (Supabase) – see db.py.
"""
from __future__ import annotations

import json
import sqlite3  # noqa: F401  (type hints)
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from nexymor_scope.db import add_column_if_missing, database_url, open_connection

DEFAULT_DB = Path("nexymor_scope.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    industry TEXT,
    employees INTEGER,
    city TEXT,
    contact TEXT,
    created_at TEXT NOT NULL,
    UNIQUE (owner, name)
);
CREATE TABLE IF NOT EXISTS assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    processes_json TEXT NOT NULL,
    settings_json TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

STATUSES = ["draft", "in_review", "delivered"]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(db_path: str | Path | None = None):
    """Open the database: a postgres URL, a file path or ':memory:'. Default: DATABASE_URL, else the local file."""
    target = db_path if db_path is not None else (database_url() or DEFAULT_DB)
    con = open_connection(target)
    con.executescript(SCHEMA)
    add_column_if_missing(con, "clients", "owner", "TEXT NOT NULL DEFAULT ''")
    from nexymor_scope.tracker import ensure_schema  # noqa: PLC0415 (avoid import cycle)
    ensure_schema(con)
    return con


def _check_client(con, client_id: int, owner: str) -> None:
    if con.execute("SELECT id FROM clients WHERE id=? AND owner=?", (client_id, owner)).fetchone() is None:
        raise KeyError(f"Client {client_id} not found")


def add_client(con, name: str, industry: str = "", employees: int | None = None,
               city: str = "", contact: str = "", owner: str = "") -> int:
    name = name.strip()
    if not name:
        raise ValueError("Client name is required.")
    if employees is not None and employees < 0:
        raise ValueError("Employees cannot be negative.")
    cur = con.execute(
        "INSERT INTO clients (owner, name, industry, employees, city, contact, created_at) VALUES (?,?,?,?,?,?,?)",
        (owner, name, industry, employees, city, contact, _now()))
    con.commit()
    return int(cur.lastrowid)


def list_clients(con, owner: str = "") -> pd.DataFrame:
    rows = con.execute("""
        SELECT c.id, c.name, c.industry, c.employees, c.city,
               COUNT(a.id) AS assessments, MAX(a.updated_at) AS last_update
        FROM clients c LEFT JOIN assessments a ON a.client_id = c.id
        WHERE c.owner = ?
        GROUP BY c.id, c.name, c.industry, c.employees, c.city ORDER BY c.name""", (owner,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows],
                        columns=["id", "name", "industry", "employees", "city", "assessments", "last_update"])


def save_assessment(con, client_id: int, title: str, processes: pd.DataFrame,
                    settings: dict, status: str = "draft", assessment_id: int | None = None,
                    owner: str = "") -> int:
    """Insert a new assessment, or update an existing one when assessment_id is given."""
    if status not in STATUSES:
        raise ValueError(f"Status must be one of {STATUSES}")
    _check_client(con, client_id, owner)
    data = processes.to_json(orient="records", force_ascii=False)
    if assessment_id is None:
        cur = con.execute(
            "INSERT INTO assessments (client_id, title, processes_json, settings_json, status, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (client_id, title, data, json.dumps(settings), status, _now(), _now()))
        con.commit()
        return int(cur.lastrowid)
    con.execute("UPDATE assessments SET title=?, processes_json=?, settings_json=?, status=?, updated_at=?"
                " WHERE id=? AND client_id=?",
                (title, data, json.dumps(settings), status, _now(), assessment_id, client_id))
    con.commit()
    return assessment_id


def list_assessments(con, client_id: int, owner: str = "") -> pd.DataFrame:
    rows = con.execute("SELECT a.id, a.title, a.status, a.created_at, a.updated_at FROM assessments a"
                       " JOIN clients c ON c.id = a.client_id WHERE a.client_id=? AND c.owner=?"
                       " ORDER BY a.updated_at DESC", (client_id, owner)).fetchall()
    return pd.DataFrame([dict(r) for r in rows], columns=["id", "title", "status", "created_at", "updated_at"])


def load_assessment(con, assessment_id: int, owner: str = "") -> tuple[pd.DataFrame, dict, dict]:
    row = con.execute("SELECT a.* FROM assessments a JOIN clients c ON c.id = a.client_id"
                      " WHERE a.id=? AND c.owner=?", (assessment_id, owner)).fetchone()
    if row is None:
        raise KeyError(f"Assessment {assessment_id} not found")
    processes = pd.DataFrame(json.loads(row["processes_json"]))
    meta = {k: row[k] for k in ("id", "client_id", "title", "status", "created_at", "updated_at")}
    return processes, json.loads(row["settings_json"]), meta


def delete_client(con, client_id: int, owner: str = "") -> None:
    """Delete a client with its assessments and tracked automations (GDPR: right to erasure)."""
    _check_client(con, client_id, owner)
    con.execute("DELETE FROM clients WHERE id=? AND owner=?", (client_id, owner))
    con.commit()
