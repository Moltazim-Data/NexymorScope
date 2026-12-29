"""Database connection: SQLite (local, tests) or Postgres (Supabase, production).

The rest of the code speaks a small sqlite3-style API: execute(sql, params) with `?`
placeholders, executescript(), commit(), rows that work as dicts. PgConnection gives
Postgres the same API, so storage.py, tracker.py and billing.py run on both.

Production: set DATABASE_URL (Streamlit secrets or environment), e.g. the Supabase
connection string  postgresql://postgres.<ref>:<password>@<host>:5432/postgres
"""
from __future__ import annotations

import os
import re
import sqlite3
import threading


def database_url() -> str | None:
    url = os.environ.get("DATABASE_URL")
    if not url:
        try:
            import streamlit as st
            url = st.secrets.get("DATABASE_URL")
        except Exception:
            url = None
    return url.strip().strip('"').strip("'").strip() if url else None


def url_problems(url: str) -> list[str]:
    """Explain what is wrong with a connection string WITHOUT showing it (no password in messages)."""
    problems = []
    names = {0x2026: "an ellipsis character \u2026 (three dots as one character)", 0x201C: "a curly quote \u201c",
             0x201D: "a curly quote \u201d", 0x2018: "a curly quote \u2018", 0x2019: "a curly quote \u2019",
             0x00A0: "a non-breaking space", 0x200B: "an invisible zero-width space"}
    for i, ch in enumerate(url):
        if ord(ch) > 127:
            problems.append(f"character {i + 1} of {len(url)} is {names.get(ord(ch), f'U+{ord(ch):04X}')}")
    if "[YOUR-PASSWORD]" in url or "YOUR-PASSWORD" in url.upper().replace("_", "-"):
        problems.append("the placeholder [YOUR-PASSWORD] is still in it")
    if " " in url:
        problems.append("it contains a space")
    if not url.startswith(("postgresql://", "postgres://")):
        problems.append("it does not start with postgresql://")
    if "@" not in url or url.count("@") > 1:
        problems.append("it needs exactly one @ (a password with @ must be written as %40)")
    return problems


def is_postgres(target) -> bool:
    return isinstance(target, str) and target.startswith(("postgres://", "postgresql://"))


class _Cursor:
    def __init__(self, rows, lastrowid):
        self._rows, self.lastrowid = rows, lastrowid

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)


class PgConnection:
    """Postgres behind the sqlite3-style API used in this project."""

    def __init__(self, url: str):
        import psycopg
        from psycopg.rows import dict_row
        self._con = psycopg.connect(url, autocommit=True, row_factory=dict_row)
        self._lock = threading.Lock()
        self.row_factory = None  # accepted and ignored, like sqlite3

    @staticmethod
    def translate(sql: str) -> str:
        sql = sql.replace("?", "%s")
        if re.match(r"\s*INSERT\s", sql, re.I) and not re.search(r"\bRETURNING\b", sql, re.I):
            sql = sql.rstrip().rstrip(";") + " RETURNING id"
        return sql

    @staticmethod
    def translate_ddl(script: str) -> list[str]:
        script = re.sub(r"INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY", script, flags=re.I)
        return [s.strip() for s in script.split(";") if s.strip()]

    def execute(self, sql: str, params=()):
        if re.match(r"\s*PRAGMA\b", sql, re.I):
            return _Cursor([], None)
        with self._lock, self._con.cursor() as cur:
            cur.execute(self.translate(sql), tuple(params))
            rows = cur.fetchall() if cur.description else []
        lastrowid = rows[0].get("id") if rows and re.match(r"\s*INSERT\s", sql, re.I) else None
        return _Cursor(rows, lastrowid)

    def executescript(self, script: str):
        with self._lock, self._con.cursor() as cur:
            for statement in self.translate_ddl(script):
                cur.execute(statement)

    def commit(self):  # autocommit
        pass

    def close(self):
        self._con.close()


def open_connection(target):
    """target: a file path, ':memory:', or a postgres URL."""
    if is_postgres(target):
        return PgConnection(target)
    con = sqlite3.connect(str(target), check_same_thread=False)  # Streamlit reruns use several threads
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def add_column_if_missing(con, table: str, column: str, ddl: str) -> None:
    """Small migration for databases created before a column existed."""
    try:
        con.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
        con.commit()
    except Exception:
        pass  # already there
