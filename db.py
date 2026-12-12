from __future__ import annotations

import os
import sqlite3
from typing import Any, Mapping
from flask import current_app, g

from config import Config, _resolve_db_path


def _dict_factory(cursor: sqlite3.Cursor, row: tuple[Any, ...]) -> dict[str, Any]:
    return {col[0]: row[idx] for idx, col in enumerate(cursor.description)}


def _get_db_path(cfg: Config | Mapping[str, Any] | None = None) -> str:
    if cfg is None:
        try:
            return _resolve_db_path(current_app.config["DATABASE_PATH"])
        except RuntimeError:
            return Config().DATABASE_PATH
    if isinstance(cfg, Mapping):
        return _resolve_db_path(str(cfg["DATABASE_PATH"]))
    return _resolve_db_path(cfg.DATABASE_PATH)


def create_connection(cfg: Config | Mapping[str, Any] | None = None) -> sqlite3.Connection:
    """Open a new SQLite connection returning dict rows with foreign keys enabled."""
    db_path = _get_db_path(cfg)
    parent = os.path.dirname(db_path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(db_path, timeout=15.0)
    conn.row_factory = _dict_factory
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db() -> sqlite3.Connection:
    """Return the per-request SQLite connection, creating it if needed."""
    if "db_conn" not in g:
        g.db_conn = create_connection(current_app.config)
    return g.db_conn


def close_db(_exc: BaseException | None = None) -> None:
    """Close the per-request SQLite connection at the end of a request."""
    conn = g.pop("db_conn", None)
    if conn is not None:
        conn.close()


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS workouts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        is_template INTEGER NOT NULL DEFAULT 0,
        template_id INTEGER NULL,
        status TEXT NOT NULL DEFAULT 'active',
        workout_date TEXT NOT NULL,
        started_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        completed_at TEXT NULL,
        notes TEXT NULL,
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (template_id) REFERENCES workouts(id) ON DELETE SET NULL
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_workouts_user_date ON workouts(user_id, is_template, workout_date)",
    "CREATE INDEX IF NOT EXISTS idx_workouts_user_status ON workouts(user_id, status)",
    """
    CREATE TABLE IF NOT EXISTS exercises (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        workout_id INTEGER NOT NULL,
        name TEXT NOT NULL,
        muscle_group TEXT NULL,
        target_sets INTEGER NOT NULL DEFAULT 3,
        target_reps TEXT NOT NULL DEFAULT '8-12',
        sort_order INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (workout_id) REFERENCES workouts(id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_exercises_user_name ON exercises(user_id, name)",
    "CREATE INDEX IF NOT EXISTS idx_exercises_workout_order ON exercises(workout_id, sort_order)",
    """
    CREATE TABLE IF NOT EXISTS sets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        workout_id INTEGER NOT NULL,
        exercise_id INTEGER NOT NULL,
        set_number INTEGER NOT NULL,
        weight REAL NOT NULL DEFAULT 0.0,
        reps INTEGER NOT NULL,
        is_completed INTEGER NOT NULL DEFAULT 1,
        logged_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
        FOREIGN KEY (workout_id) REFERENCES workouts(id) ON DELETE CASCADE,
        FOREIGN KEY (exercise_id) REFERENCES exercises(id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_sets_user_exercise ON sets(user_id, exercise_id)",
    "CREATE INDEX IF NOT EXISTS idx_sets_workout ON sets(workout_id)",
]


def init_db(cfg: Config | Mapping[str, Any] | None = None) -> None:
    """Create the SQLite database file and required tables if they do not exist."""
    conn = create_connection(cfg)
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
        for stmt in SCHEMA_STATEMENTS:
            conn.execute(stmt)
        conn.commit()
    finally:
        conn.close()
