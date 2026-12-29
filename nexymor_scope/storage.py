"""Consultant workspace: save clients and their process assessments in SQLite.

One local file (nexymor_scope.db) holds everything, so a consultant can manage
many client companies and come back to an assessment later.
Plain sqlite3 from the standard library: no server, easy to test.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

DEFAULT_DB = Path("nexymor_scope.db")

SCHEMA = """
CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    industry TEXT,
    employees INTEGER,
    city TEXT,
    contact TEXT,
    created_at TEXT NOT NULL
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


def connect(db_path: str | Path = DEFAULT_DB) -> sqlite3.Connection:
    con = sqlite3.connect(str(db_path), check_same_thread=False)  # Streamlit reruns use several threads
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.executescript(SCHEMA)
    return con


def add_client(con: sqlite3.Connection, name: str, industry: str = "", employees: int | None = None,
               city: str = "", contact: str = "") -> int:
    name = name.strip()
    if not name:
        raise ValueError("Client name is required.")
    if employees is not None and employees < 0:
        raise ValueError("Employees cannot be negative.")
    cur = con.execute(
        "INSERT INTO clients (name, industry, employees, city, contact, created_at) VALUES (?,?,?,?,?,?)",
        (name, industry, employees, city, contact, _now()))
    con.commit()
    return int(cur.lastrowid)


def list_clients(con: sqlite3.Connection) -> pd.DataFrame:
    rows = con.execute("""
        SELECT c.id, c.name, c.industry, c.employees, c.city,
               COUNT(a.id) AS assessments, MAX(a.updated_at) AS last_update
        FROM clients c LEFT JOIN assessments a ON a.client_id = c.id
        GROUP BY c.id ORDER BY c.name""").fetchall()
    return pd.DataFrame([dict(r) for r in rows],
                        columns=["id", "name", "industry", "employees", "city", "assessments", "last_update"])


def save_assessment(con: sqlite3.Connection, client_id: int, title: str, processes: pd.DataFrame,
                    settings: dict, status: str = "draft", assessment_id: int | None = None) -> int:
    """Insert a new assessment, or update an existing one when assessment_id is given."""
    if status not in STATUSES:
        raise ValueError(f"Status must be one of {STATUSES}")
    data = processes.to_json(orient="records", force_ascii=False)
    if assessment_id is None:
        cur = con.execute(
            "INSERT INTO assessments (client_id, title, processes_json, settings_json, status, created_at, updated_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (client_id, title, data, json.dumps(settings), status, _now(), _now()))
        con.commit()
        return int(cur.lastrowid)
    con.execute("UPDATE assessments SET title=?, processes_json=?, settings_json=?, status=?, updated_at=? WHERE id=?",
                (title, data, json.dumps(settings), status, _now(), assessment_id))
    con.commit()
    return assessment_id


def list_assessments(con: sqlite3.Connection, client_id: int) -> pd.DataFrame:
    rows = con.execute("SELECT id, title, status, created_at, updated_at FROM assessments "
                       "WHERE client_id=? ORDER BY updated_at DESC", (client_id,)).fetchall()
    return pd.DataFrame([dict(r) for r in rows], columns=["id", "title", "status", "created_at", "updated_at"])


def load_assessment(con: sqlite3.Connection, assessment_id: int) -> tuple[pd.DataFrame, dict, dict]:
    row = con.execute("SELECT * FROM assessments WHERE id=?", (assessment_id,)).fetchone()
    if row is None:
        raise KeyError(f"Assessment {assessment_id} not found")
    processes = pd.DataFrame(json.loads(row["processes_json"]))
    meta = {k: row[k] for k in ("id", "client_id", "title", "status", "created_at", "updated_at")}
    return processes, json.loads(row["settings_json"]), meta


def delete_client(con: sqlite3.Connection, client_id: int) -> None:
    """Delete a client and all its assessments (GDPR: right to erasure)."""
    con.execute("DELETE FROM clients WHERE id=?", (client_id,))
    con.commit()
