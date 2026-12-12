import re
from typing import Any, Mapping
import pymysql
from pymysql.cursors import DictCursor
from flask import current_app, g

from config import Config

_VALID_DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _validate_db_name(db_name: str) -> str:
    if not _VALID_DB_NAME_RE.match(db_name):
        raise ValueError(
            f"Invalid database name '{db_name}'. Only letters, numbers, and underscores are allowed."
        )
    return db_name


def _get_config(cfg: Config | Mapping[str, Any] | None = None) -> dict[str, Any]:
    if cfg is None:
        try:
            app_cfg = current_app.config
            return {
                "DB_HOST": app_cfg["DB_HOST"],
                "DB_USER": app_cfg["DB_USER"],
                "DB_PASSWORD": app_cfg["DB_PASSWORD"],
                "DB_PORT": int(app_cfg["DB_PORT"]),
                "DB_NAME": app_cfg["DB_NAME"],
            }
        except RuntimeError:
            c = Config()
            return {
                "DB_HOST": c.DB_HOST,
                "DB_USER": c.DB_USER,
                "DB_PASSWORD": c.DB_PASSWORD,
                "DB_PORT": int(c.DB_PORT),
                "DB_NAME": c.DB_NAME,
            }
    if isinstance(cfg, Mapping):
        return {
            "DB_HOST": cfg["DB_HOST"],
            "DB_USER": cfg["DB_USER"],
            "DB_PASSWORD": cfg["DB_PASSWORD"],
            "DB_PORT": int(cfg["DB_PORT"]),
            "DB_NAME": cfg["DB_NAME"],
        }
    return {
        "DB_HOST": cfg.DB_HOST,
        "DB_USER": cfg.DB_USER,
        "DB_PASSWORD": cfg.DB_PASSWORD,
        "DB_PORT": int(cfg.DB_PORT),
        "DB_NAME": cfg.DB_NAME,
    }


def create_connection(
    cfg: Config | Mapping[str, Any] | None = None,
    include_database: bool = True,
) -> pymysql.connections.Connection:
    """Open a new PyMySQL connection using DictCursor."""
    params = _get_config(cfg)
    kwargs: dict[str, Any] = {
        "host": params["DB_HOST"],
        "user": params["DB_USER"],
        "password": params["DB_PASSWORD"],
        "port": params["DB_PORT"],
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
    }
    if include_database:
        kwargs["database"] = _validate_db_name(params["DB_NAME"])
    return pymysql.connect(**kwargs)


def get_db() -> pymysql.connections.Connection:
    """Return the per-request MySQL connection, creating it if needed."""
    if "db_conn" not in g:
        g.db_conn = create_connection(current_app.config, include_database=True)
    return g.db_conn


def close_db(_exc: BaseException | None = None) -> None:
    """Close the per-request MySQL connection at the end of a request."""
    conn = g.pop("db_conn", None)
    if conn is not None:
        conn.close()


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INT AUTO_INCREMENT PRIMARY KEY,
        username VARCHAR(80) NOT NULL UNIQUE,
        email VARCHAR(120) NOT NULL UNIQUE,
        password_hash VARCHAR(255) NOT NULL,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS workouts (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        name VARCHAR(120) NOT NULL,
        is_template TINYINT(1) NOT NULL DEFAULT 0,
        template_id INT NULL,
        status VARCHAR(20) NOT NULL DEFAULT 'active',
        workout_date DATE NOT NULL,
        started_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        completed_at DATETIME NULL,
        notes TEXT NULL,
        CONSTRAINT fk_workouts_user FOREIGN KEY (user_id)
            REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_workouts_template FOREIGN KEY (template_id)
            REFERENCES workouts(id) ON DELETE SET NULL,
        INDEX idx_workouts_user_date (user_id, is_template, workout_date),
        INDEX idx_workouts_user_status (user_id, status)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS exercises (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        workout_id INT NOT NULL,
        name VARCHAR(120) NOT NULL,
        muscle_group VARCHAR(60) NULL,
        target_sets INT NOT NULL DEFAULT 3,
        target_reps VARCHAR(30) NOT NULL DEFAULT '8-12',
        sort_order INT NOT NULL DEFAULT 0,
        created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_exercises_user FOREIGN KEY (user_id)
            REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_exercises_workout FOREIGN KEY (workout_id)
            REFERENCES workouts(id) ON DELETE CASCADE,
        INDEX idx_exercises_user_name (user_id, name),
        INDEX idx_exercises_workout_order (workout_id, sort_order)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS sets (
        id INT AUTO_INCREMENT PRIMARY KEY,
        user_id INT NOT NULL,
        workout_id INT NOT NULL,
        exercise_id INT NOT NULL,
        set_number INT NOT NULL,
        weight DECIMAL(6, 2) NOT NULL DEFAULT 0.00,
        reps INT NOT NULL,
        is_completed TINYINT(1) NOT NULL DEFAULT 1,
        logged_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        CONSTRAINT fk_sets_user FOREIGN KEY (user_id)
            REFERENCES users(id) ON DELETE CASCADE,
        CONSTRAINT fk_sets_workout FOREIGN KEY (workout_id)
            REFERENCES workouts(id) ON DELETE CASCADE,
        CONSTRAINT fk_sets_exercise FOREIGN KEY (exercise_id)
            REFERENCES exercises(id) ON DELETE CASCADE,
        INDEX idx_sets_user_exercise (user_id, exercise_id),
        INDEX idx_sets_workout (workout_id)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
]


def init_db(cfg: Config | Mapping[str, Any] | None = None) -> None:
    """Create the MySQL database and required tables if they do not exist."""
    params = _get_config(cfg)
    db_name = _validate_db_name(params["DB_NAME"])

    server_conn = create_connection(params, include_database=False)
    try:
        with server_conn.cursor() as cursor:
            cursor.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
        server_conn.commit()
    finally:
        server_conn.close()

    db_conn = create_connection(params, include_database=True)
    try:
        with db_conn.cursor() as cursor:
            for stmt in SCHEMA_STATEMENTS:
                cursor.execute(stmt)
        db_conn.commit()
    finally:
        db_conn.close()
