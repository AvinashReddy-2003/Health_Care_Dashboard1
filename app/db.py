"""SQLite data layer. All queries are parameterised."""
import os
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import current_app, g

TS_FORMAT = "%Y-%m-%dT%H:%M:%S.%fZ"  # fixed width => string order == time order

SCHEMA = """
CREATE TABLE IF NOT EXISTS symptom_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id  TEXT    NOT NULL,
    description TEXT    NOT NULL CHECK (length(trim(description)) > 0),
    severity    INTEGER NOT NULL CHECK (severity BETWEEN 1 AND 10),
    timestamp   TEXT    NOT NULL,
    UNIQUE (patient_id, timestamp)
);
CREATE INDEX IF NOT EXISTS idx_logs_patient_ts ON symptom_logs (patient_id, timestamp);
"""


def get_db():
    if "db" not in g:
        path = current_app.config["DATABASE"]
        if path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        g.db = sqlite3.connect(path)
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        get_db().executescript(SCHEMA)


def now_utc():
    return datetime.now(timezone.utc)


def insert_log(patient_id, description, severity, timestamp=None):
    """Insert a log; bump the timestamp by 1µs on collision so each is unique."""
    ts = timestamp or now_utc()
    conn = get_db()
    for _ in range(10):
        try:
            cur = conn.execute(
                "INSERT INTO symptom_logs (patient_id, description, severity, timestamp) "
                "VALUES (?, ?, ?, ?)",
                (patient_id, description, severity, ts.strftime(TS_FORMAT)),
            )
            conn.commit()
            return get_log(cur.lastrowid)
        except sqlite3.IntegrityError:
            conn.rollback()
            ts += timedelta(microseconds=1)
    raise RuntimeError("Could not allocate a unique timestamp")


def get_log(log_id):
    row = get_db().execute("SELECT * FROM symptom_logs WHERE id = ?", (log_id,)).fetchone()
    return dict(row)


def list_logs(patient_id):
    rows = get_db().execute(
        "SELECT * FROM symptom_logs WHERE patient_id = ? ORDER BY timestamp ASC",
        (patient_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def daily_average(patient_id, days=30):
    """Average severity per UTC day over the last `days` days (days with data only)."""
    cutoff = (now_utc() - timedelta(days=days)).strftime(TS_FORMAT)
    rows = get_db().execute(
        "SELECT substr(timestamp, 1, 10) AS date, "
        "ROUND(AVG(severity), 2) AS average, COUNT(*) AS count "
        "FROM symptom_logs WHERE patient_id = ? AND timestamp >= ? "
        "GROUP BY date ORDER BY date ASC",
        (patient_id, cutoff),
    ).fetchall()
    return [dict(r) for r in rows]
