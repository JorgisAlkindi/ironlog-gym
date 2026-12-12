from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any
import pymysql


def _to_float(val: Any) -> float:
    if val is None:
        return 0.0
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def _format_date(val: Any) -> str:
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d")
    if isinstance(val, date):
        return val.isoformat()
    return str(val) if val is not None else ""


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_user_by_id(conn: pymysql.connections.Connection, user_id: int) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, username, email, password_hash, created_at FROM users WHERE id = %s",
            (user_id,),
        )
        return cur.fetchone()


def get_user_by_identifier(
    conn: pymysql.connections.Connection, identifier: str
) -> dict[str, Any] | None:
    cleaned = identifier.strip()
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, username, email, password_hash, created_at "
            "FROM users WHERE username = %s OR email = %s",
            (cleaned, cleaned),
        )
        return cur.fetchone()


def user_exists(conn: pymysql.connections.Connection, username: str, email: str) -> str | None:
    """Return conflicting field name ('username' or 'email') if already taken, else None."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT username, email FROM users WHERE username = %s OR email = %s",
            (username.strip(), email.strip().lower()),
        )
        row = cur.fetchone()
    if not row:
        return None
    if row["username"].lower() == username.strip().lower():
        return "username"
    return "email"


def create_user(
    conn: pymysql.connections.Connection,
    username: str,
    email: str,
    password_hash: str,
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
            (username.strip(), email.strip().lower(), password_hash),
        )
        user_id = cur.lastrowid
    conn.commit()
    return int(user_id)


# ---------------------------------------------------------------------------
# Program Templates (workouts with is_template = 1)
# ---------------------------------------------------------------------------

def list_templates(conn: pymysql.connections.Connection, user_id: int) -> list[dict[str, Any]]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, name, notes, started_at FROM workouts "
            "WHERE user_id = %s AND is_template = 1 ORDER BY id DESC",
            (user_id,),
        )
        templates = cur.fetchall()
        if not templates:
            return []
        template_ids = [t["id"] for t in templates]
        placeholders = ", ".join(["%s"] * len(template_ids))
        cur.execute(
            f"SELECT id, workout_id, name, muscle_group, target_sets, target_reps, sort_order "
            f"FROM exercises WHERE user_id = %s AND workout_id IN ({placeholders}) "
            f"ORDER BY sort_order ASC, id ASC",
            [user_id, *template_ids],
        )
        ex_rows = cur.fetchall()

    by_workout: dict[int, list[dict[str, Any]]] = {}
    for ex in ex_rows:
        by_workout.setdefault(ex["workout_id"], []).append(ex)

    for tpl in templates:
        tpl["exercises"] = by_workout.get(tpl["id"], [])
    return templates


def get_template(
    conn: pymysql.connections.Connection, user_id: int, template_id: int
) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, name, notes FROM workouts "
            "WHERE id = %s AND user_id = %s AND is_template = 1",
            (template_id, user_id),
        )
        tpl = cur.fetchone()
        if not tpl:
            return None
        cur.execute(
            "SELECT id, name, muscle_group, target_sets, target_reps, sort_order "
            "FROM exercises WHERE workout_id = %s AND user_id = %s "
            "ORDER BY sort_order ASC, id ASC",
            (template_id, user_id),
        )
        tpl["exercises"] = cur.fetchall()
    return tpl


def create_template(
    conn: pymysql.connections.Connection,
    user_id: int,
    name: str,
    notes: str,
    exercises_data: list[dict[str, Any]],
) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO workouts (user_id, name, is_template, status, workout_date, notes) "
            "VALUES (%s, %s, 1, 'template', CURDATE(), %s)",
            (user_id, name.strip(), notes.strip() or None),
        )
        tpl_id = int(cur.lastrowid)
        for idx, ex in enumerate(exercises_data):
            ex_name = str(ex.get("name", "")).strip()
            if not ex_name:
                continue
            cur.execute(
                "INSERT INTO exercises "
                "(user_id, workout_id, name, muscle_group, target_sets, target_reps, sort_order) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    user_id,
                    tpl_id,
                    ex_name,
                    str(ex.get("muscle_group", "")).strip() or None,
                    max(1, int(ex.get("target_sets") or 3)),
                    str(ex.get("target_reps") or "8-12").strip()[:30],
                    idx,
                ),
            )
    conn.commit()
    return tpl_id


def update_template(
    conn: pymysql.connections.Connection,
    user_id: int,
    template_id: int,
    name: str,
    notes: str,
    exercises_data: list[dict[str, Any]],
) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM workouts WHERE id = %s AND user_id = %s AND is_template = 1",
            (template_id, user_id),
        )
        if not cur.fetchone():
            return False

        cur.execute(
            "UPDATE workouts SET name = %s, notes = %s "
            "WHERE id = %s AND user_id = %s AND is_template = 1",
            (name.strip(), notes.strip() or None, template_id, user_id),
        )
        cur.execute(
            "DELETE FROM exercises WHERE workout_id = %s AND user_id = %s",
            (template_id, user_id),
        )
        for idx, ex in enumerate(exercises_data):
            ex_name = str(ex.get("name", "")).strip()
            if not ex_name:
                continue
            cur.execute(
                "INSERT INTO exercises "
                "(user_id, workout_id, name, muscle_group, target_sets, target_reps, sort_order) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    user_id,
                    template_id,
                    ex_name,
                    str(ex.get("muscle_group", "")).strip() or None,
                    max(1, int(ex.get("target_sets") or 3)),
                    str(ex.get("target_reps") or "8-12").strip()[:30],
                    idx,
                ),
            )
    conn.commit()
    return True


def delete_template(conn: pymysql.connections.Connection, user_id: int, template_id: int) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM workouts WHERE id = %s AND user_id = %s AND is_template = 1",
            (template_id, user_id),
        )
        deleted = cur.rowcount > 0
    conn.commit()
    return deleted


def seed_starter_ppl(conn: pymysql.connections.Connection, user_id: int) -> list[int]:
    """Create starter Push, Pull, Legs split templates for the user."""
    starter = [
        (
            "Push Day",
            "Dada, Bahu, Trisep",
            [
                {"name": "Bench Press", "muscle_group": "Dada", "target_sets": 4, "target_reps": "6-8"},
                {"name": "Incline Dumbbell Press", "muscle_group": "Dada", "target_sets": 3, "target_reps": "8-12"},
                {"name": "Overhead Press", "muscle_group": "Bahu", "target_sets": 3, "target_reps": "8-10"},
                {"name": "Lateral Raise", "muscle_group": "Bahu", "target_sets": 3, "target_reps": "12-15"},
                {"name": "Tricep Pushdown", "muscle_group": "Trisep", "target_sets": 3, "target_reps": "10-12"},
            ],
        ),
        (
            "Pull Day",
            "Punggung, Bisep, Rear Delt",
            [
                {"name": "Lat Pulldown", "muscle_group": "Punggung", "target_sets": 4, "target_reps": "8-12"},
                {"name": "Barbell Row", "muscle_group": "Punggung", "target_sets": 3, "target_reps": "8-10"},
                {"name": "Seated Cable Row", "muscle_group": "Punggung", "target_sets": 3, "target_reps": "10-12"},
                {"name": "Face Pull", "muscle_group": "Bahu", "target_sets": 3, "target_reps": "12-15"},
                {"name": "Barbell Curl", "muscle_group": "Bisep", "target_sets": 3, "target_reps": "10-12"},
            ],
        ),
        (
            "Legs Day",
            "Kaki & Core",
            [
                {"name": "Squat", "muscle_group": "Kaki", "target_sets": 4, "target_reps": "6-8"},
                {"name": "Romanian Deadlift", "muscle_group": "Hamstring", "target_sets": 3, "target_reps": "8-10"},
                {"name": "Leg Press", "muscle_group": "Kaki", "target_sets": 3, "target_reps": "10-12"},
                {"name": "Leg Curl", "muscle_group": "Hamstring", "target_sets": 3, "target_reps": "12-15"},
                {"name": "Standing Calf Raise", "muscle_group": "Betis", "target_sets": 4, "target_reps": "12-15"},
            ],
        ),
    ]
    ids: list[int] = []
    for name, notes, exercises in starter:
        ids.append(create_template(conn, user_id, name, notes, exercises))
    return ids


# ---------------------------------------------------------------------------
# Active Workouts & Set Logging
# ---------------------------------------------------------------------------

def get_active_workout(conn: pymysql.connections.Connection, user_id: int) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM workouts "
            "WHERE user_id = %s AND is_template = 0 AND status = 'active' "
            "ORDER BY started_at DESC, id DESC LIMIT 1",
            (user_id,),
        )
        row = cur.fetchone()
    if not row:
        return None
    return get_workout_detail(conn, user_id, int(row["id"]))


def start_workout(
    conn: pymysql.connections.Connection,
    user_id: int,
    name: str | None = None,
    template_id: int | None = None,
    workout_date: str | None = None,
) -> int:
    tpl_exercises: list[dict[str, Any]] = []
    resolved_tpl_id: int | None = None
    resolved_name = (name or "").strip()

    if template_id is not None:
        tpl = get_template(conn, user_id, template_id)
        if tpl is None:
            raise ValueError("Template latihan tidak ditemukan atau bukan milik Anda.")
        resolved_tpl_id = tpl["id"]
        if not resolved_name:
            resolved_name = tpl["name"]
        tpl_exercises = tpl["exercises"]

    if not resolved_name:
        resolved_name = "Latihan Bebas"

    chosen_date = workout_date or date.today().isoformat()

    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO workouts "
            "(user_id, name, is_template, template_id, status, workout_date) "
            "VALUES (%s, %s, 0, %s, 'active', %s)",
            (user_id, resolved_name, resolved_tpl_id, chosen_date),
        )
        workout_id = int(cur.lastrowid)

        for idx, ex in enumerate(tpl_exercises):
            cur.execute(
                "INSERT INTO exercises "
                "(user_id, workout_id, name, muscle_group, target_sets, target_reps, sort_order) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                (
                    user_id,
                    workout_id,
                    ex["name"],
                    ex.get("muscle_group"),
                    ex.get("target_sets", 3),
                    ex.get("target_reps", "8-12"),
                    idx,
                ),
            )
    conn.commit()
    return workout_id


def get_workout_detail(
    conn: pymysql.connections.Connection, user_id: int, workout_id: int
) -> dict[str, Any] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, user_id, name, is_template, template_id, status, "
            "workout_date, started_at, completed_at, notes "
            "FROM workouts WHERE id = %s AND user_id = %s AND is_template = 0",
            (workout_id, user_id),
        )
        workout = cur.fetchone()
        if not workout:
            return None

        cur.execute(
            "SELECT id, workout_id, name, muscle_group, target_sets, target_reps, sort_order "
            "FROM exercises WHERE workout_id = %s AND user_id = %s "
            "ORDER BY sort_order ASC, id ASC",
            (workout_id, user_id),
        )
        exercises = cur.fetchall()

        cur.execute(
            "SELECT id, exercise_id, set_number, weight, reps, is_completed, logged_at "
            "FROM sets WHERE workout_id = %s AND user_id = %s "
            "ORDER BY exercise_id ASC, set_number ASC, id ASC",
            (workout_id, user_id),
        )
        sets_rows = cur.fetchall()

    pr_map = _get_pr_map(conn, user_id)

    sets_by_ex: dict[int, list[dict[str, Any]]] = {}
    total_volume = 0.0
    for s in sets_rows:
        w = _to_float(s["weight"])
        r = int(s["reps"])
        total_volume += w * r
        s["weight"] = w
        s["reps"] = r
        s["volume"] = round(w * r, 2)
        sets_by_ex.setdefault(s["exercise_id"], []).append(s)

    for ex in exercises:
        ex_sets = sets_by_ex.get(ex["id"], [])
        ex["sets"] = ex_sets
        pr_info = pr_map.get(ex["name"].strip().lower())
        ex["pr_weight"] = pr_info["weight"] if pr_info else 0.0
        ex["pr_reps"] = pr_info["reps"] if pr_info else 0

    workout["workout_date_str"] = _format_date(workout["workout_date"])
    workout["exercises"] = exercises
    workout["total_sets"] = len(sets_rows)
    workout["total_volume"] = round(total_volume, 2)
    return workout


def add_exercise_to_workout(
    conn: pymysql.connections.Connection,
    user_id: int,
    workout_id: int,
    name: str,
    muscle_group: str = "",
    target_sets: int = 3,
    target_reps: str = "8-12",
) -> dict[str, Any] | None:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Nama gerakan wajib diisi.")

    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM workouts WHERE id = %s AND user_id = %s AND is_template = 0",
            (workout_id, user_id),
        )
        if not cur.fetchone():
            return None

        cur.execute(
            "SELECT COALESCE(MAX(sort_order), -1) + 1 AS next_order "
            "FROM exercises WHERE workout_id = %s AND user_id = %s",
            (workout_id, user_id),
        )
        next_order = int(cur.fetchone()["next_order"])

        cur.execute(
            "INSERT INTO exercises "
            "(user_id, workout_id, name, muscle_group, target_sets, target_reps, sort_order) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s)",
            (
                user_id,
                workout_id,
                clean_name,
                muscle_group.strip() or None,
                max(1, int(target_sets or 3)),
                (target_reps or "8-12").strip()[:30],
                next_order,
            ),
        )
        ex_id = int(cur.lastrowid)
    conn.commit()

    pr_map = _get_pr_map(conn, user_id)
    pr_info = pr_map.get(clean_name.lower())
    return {
        "id": ex_id,
        "workout_id": workout_id,
        "name": clean_name,
        "muscle_group": muscle_group.strip() or None,
        "target_sets": max(1, int(target_sets or 3)),
        "target_reps": (target_reps or "8-12").strip()[:30],
        "sets": [],
        "pr_weight": pr_info["weight"] if pr_info else 0.0,
        "pr_reps": pr_info["reps"] if pr_info else 0,
    }


def remove_exercise_from_workout(
    conn: pymysql.connections.Connection, user_id: int, exercise_id: int
) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM exercises WHERE id = %s AND user_id = %s",
            (exercise_id, user_id),
        )
        deleted = cur.rowcount > 0
    conn.commit()
    return deleted


def _get_best_set_for_exercise(
    conn: pymysql.connections.Connection,
    user_id: int,
    exercise_name: str,
    exclude_set_id: int | None = None,
) -> dict[str, Any] | None:
    sql = (
        "SELECT s.id, s.weight, s.reps, w.workout_date "
        "FROM sets s "
        "JOIN exercises e ON s.exercise_id = e.id "
        "JOIN workouts w ON s.workout_id = w.id "
        "WHERE s.user_id = %s AND w.user_id = %s AND w.is_template = 0 "
        "AND LOWER(TRIM(e.name)) = LOWER(TRIM(%s)) "
    )
    params: list[Any] = [user_id, user_id, exercise_name]
    if exclude_set_id is not None:
        sql += "AND s.id != %s "
        params.append(exclude_set_id)
    sql += "ORDER BY s.weight DESC, s.reps DESC, s.logged_at ASC LIMIT 1"

    with conn.cursor() as cur:
        cur.execute(sql, params)
        row = cur.fetchone()
    if not row:
        return None
    return {
        "id": row["id"],
        "weight": _to_float(row["weight"]),
        "reps": int(row["reps"]),
        "workout_date": _format_date(row["workout_date"]),
    }


def log_set(
    conn: pymysql.connections.Connection,
    user_id: int,
    workout_id: int,
    exercise_id: int,
    weight: float,
    reps: int,
) -> dict[str, Any] | None:
    if weight < 0:
        raise ValueError("Beban tidak boleh negatif.")
    if reps <= 0:
        raise ValueError("Repetisi harus lebih dari 0.")

    with conn.cursor() as cur:
        cur.execute(
            "SELECT e.id, e.name "
            "FROM exercises e "
            "JOIN workouts w ON e.workout_id = w.id "
            "WHERE e.id = %s AND e.workout_id = %s AND e.user_id = %s AND w.is_template = 0",
            (exercise_id, workout_id, user_id),
        )
        ex_row = cur.fetchone()
        if not ex_row:
            return None

        prev_best = _get_best_set_for_exercise(conn, user_id, ex_row["name"])
        is_pr = False
        if weight > 0:
            if prev_best is None or prev_best["weight"] <= 0:
                is_pr = True
            elif weight > prev_best["weight"]:
                is_pr = True
            elif weight == prev_best["weight"] and reps > prev_best["reps"]:
                is_pr = True

        cur.execute(
            "SELECT COALESCE(MAX(set_number), 0) + 1 AS next_num "
            "FROM sets WHERE exercise_id = %s AND user_id = %s",
            (exercise_id, user_id),
        )
        next_num = int(cur.fetchone()["next_num"])

        cur.execute(
            "INSERT INTO sets (user_id, workout_id, exercise_id, set_number, weight, reps) "
            "VALUES (%s, %s, %s, %s, %s, %s)",
            (user_id, workout_id, exercise_id, next_num, round(weight, 2), reps),
        )
        set_id = int(cur.lastrowid)
    conn.commit()

    return {
        "id": set_id,
        "workout_id": workout_id,
        "exercise_id": exercise_id,
        "exercise_name": ex_row["name"],
        "set_number": next_num,
        "weight": round(float(weight), 2),
        "reps": int(reps),
        "volume": round(float(weight) * int(reps), 2),
        "is_pr": is_pr,
    }


def delete_set(conn: pymysql.connections.Connection, user_id: int, set_id: int) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id, exercise_id FROM sets WHERE id = %s AND user_id = %s",
            (set_id, user_id),
        )
        row = cur.fetchone()
        if not row:
            return False
        ex_id = int(row["exercise_id"])
        cur.execute("DELETE FROM sets WHERE id = %s AND user_id = %s", (set_id, user_id))

        # Renumber remaining sets sequentially for clean display
        cur.execute(
            "SELECT id FROM sets WHERE exercise_id = %s AND user_id = %s "
            "ORDER BY set_number ASC, id ASC",
            (ex_id, user_id),
        )
        remaining = cur.fetchall()
        for idx, r in enumerate(remaining, start=1):
            cur.execute(
                "UPDATE sets SET set_number = %s WHERE id = %s AND user_id = %s",
                (idx, r["id"], user_id),
            )
    conn.commit()
    return True


def finish_workout(
    conn: pymysql.connections.Connection,
    user_id: int,
    workout_id: int,
    notes: str | None = None,
) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE workouts "
            "SET status = 'completed', completed_at = COALESCE(completed_at, NOW()), "
            "notes = COALESCE(%s, notes) "
            "WHERE id = %s AND user_id = %s AND is_template = 0",
            (notes.strip() if notes else None, workout_id, user_id),
        )
        updated = cur.rowcount > 0
    conn.commit()
    return updated


def delete_workout(conn: pymysql.connections.Connection, user_id: int, workout_id: int) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM workouts WHERE id = %s AND user_id = %s AND is_template = 0",
            (workout_id, user_id),
        )
        deleted = cur.rowcount > 0
    conn.commit()
    return deleted


# ---------------------------------------------------------------------------
# Dashboard, Progressive Overload, History & Personal Records
# ---------------------------------------------------------------------------

def _get_pr_map(conn: pymysql.connections.Connection, user_id: int) -> dict[str, dict[str, Any]]:
    """Return map of lowercase exercise name -> PR dict for this user."""
    records = get_personal_records(conn, user_id)
    return {rec["exercise_key"]: rec for rec in records}


def get_personal_records(
    conn: pymysql.connections.Connection, user_id: int
) -> list[dict[str, Any]]:
    """Compute highest weight (and best reps at that weight) per exercise for a single user."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT "
            "  LOWER(TRIM(e.name)) AS exercise_key, "
            "  MIN(TRIM(e.name)) AS display_name, "
            "  MAX(s.weight) AS max_weight, "
            "  s.reps, "
            "  w.workout_date, "
            "  w.id AS workout_id, "
            "  s.id AS set_id, "
            "  s.logged_at "
            "FROM sets s "
            "JOIN exercises e ON s.exercise_id = e.id "
            "JOIN workouts w ON s.workout_id = w.id "
            "WHERE s.user_id = %s AND w.user_id = %s AND w.is_template = 0 "
            "GROUP BY LOWER(TRIM(e.name)), s.weight, s.reps, w.workout_date, w.id, s.id, s.logged_at "
            "ORDER BY exercise_key ASC, s.weight DESC, s.reps DESC, s.logged_at ASC",
            (user_id, user_id),
        )
        rows = cur.fetchall()

    best_by_ex: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = row["exercise_key"]
        if key in best_by_ex:
            continue
        weight = _to_float(row["max_weight"])
        reps = int(row["reps"])
        est_1rm = round(weight * (1 + reps / 30.0), 1) if weight > 0 else 0.0
        best_by_ex[key] = {
            "exercise_key": key,
            "exercise_name": row["display_name"],
            "weight": weight,
            "reps": reps,
            "est_1rm": est_1rm,
            "workout_date": _format_date(row["workout_date"]),
            "workout_id": int(row["workout_id"]),
            "set_id": int(row["set_id"]),
        }

    return sorted(best_by_ex.values(), key=lambda r: (-r["weight"], r["exercise_name"].lower()))


def get_user_exercise_names(conn: pymysql.connections.Connection, user_id: int) -> list[str]:
    """Return distinct exercise names logged with sets by this user."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT MIN(TRIM(e.name)) AS name "
            "FROM exercises e "
            "JOIN workouts w ON e.workout_id = w.id "
            "JOIN sets s ON s.exercise_id = e.id "
            "WHERE e.user_id = %s AND w.user_id = %s AND w.is_template = 0 "
            "GROUP BY LOWER(TRIM(e.name)) "
            "ORDER BY COUNT(s.id) DESC, name ASC",
            (user_id, user_id),
        )
        return [r["name"] for r in cur.fetchall()]


def get_all_known_exercise_names(conn: pymysql.connections.Connection, user_id: int) -> list[str]:
    """Return distinct exercise names from user's templates and workouts for autocomplete."""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT MIN(TRIM(name)) AS name FROM exercises "
            "WHERE user_id = %s GROUP BY LOWER(TRIM(name)) ORDER BY name ASC",
            (user_id,),
        )
        user_names = [r["name"] for r in cur.fetchall()]

    defaults = [
        "Bench Press",
        "Incline Dumbbell Press",
        "Squat",
        "Deadlift",
        "Romanian Deadlift",
        "Overhead Press",
        "Lat Pulldown",
        "Barbell Row",
        "Pull Up",
        "Leg Press",
        "Lateral Raise",
        "Barbell Curl",
        "Tricep Pushdown",
    ]
    seen = {n.lower() for n in user_names}
    combined = list(user_names)
    for d in defaults:
        if d.lower() not in seen:
            combined.append(d)
            seen.add(d.lower())
    return combined


def get_exercise_progress(
    conn: pymysql.connections.Connection, user_id: int, exercise_name: str
) -> list[dict[str, Any]]:
    """Return progressive overload series grouped by workout date for Chart.js."""
    if not exercise_name.strip():
        return []
    with conn.cursor() as cur:
        cur.execute(
            "SELECT "
            "  w.workout_date, "
            "  MAX(s.weight) AS max_weight, "
            "  SUM(s.weight * s.reps) AS total_volume, "
            "  COUNT(s.id) AS total_sets, "
            "  MAX(s.reps) AS best_reps, "
            "  MAX(s.weight * (1 + s.reps / 30.0)) AS est_1rm "
            "FROM sets s "
            "JOIN exercises e ON s.exercise_id = e.id "
            "JOIN workouts w ON s.workout_id = w.id "
            "WHERE s.user_id = %s AND w.user_id = %s AND w.is_template = 0 "
            "AND LOWER(TRIM(e.name)) = LOWER(TRIM(%s)) "
            "GROUP BY w.workout_date "
            "ORDER BY w.workout_date ASC",
            (user_id, user_id, exercise_name.strip()),
        )
        rows = cur.fetchall()

    return [
        {
            "date": _format_date(r["workout_date"]),
            "max_weight": _to_float(r["max_weight"]),
            "total_volume": round(_to_float(r["total_volume"]), 1),
            "total_sets": int(r["total_sets"]),
            "best_reps": int(r["best_reps"]),
            "est_1rm": round(_to_float(r["est_1rm"]), 1),
        }
        for r in rows
    ]


def get_dashboard_summary(conn: pymysql.connections.Connection, user_id: int) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COUNT(*) AS total_workouts "
            "FROM workouts WHERE user_id = %s AND is_template = 0 AND status = 'completed'",
            (user_id,),
        )
        total_workouts = int(cur.fetchone()["total_workouts"])

        cur.execute(
            "SELECT COUNT(*) AS recent_workouts "
            "FROM workouts WHERE user_id = %s AND is_template = 0 "
            "AND status = 'completed' AND workout_date >= DATE_SUB(CURDATE(), INTERVAL 7 DAY)",
            (user_id,),
        )
        workouts_last_7d = int(cur.fetchone()["recent_workouts"])

        cur.execute(
            "SELECT COALESCE(SUM(s.weight * s.reps), 0) AS total_volume, COUNT(s.id) AS total_sets "
            "FROM sets s "
            "JOIN workouts w ON s.workout_id = w.id "
            "WHERE s.user_id = %s AND w.user_id = %s AND w.is_template = 0",
            (user_id, user_id),
        )
        agg = cur.fetchone()
        total_volume = round(_to_float(agg["total_volume"]), 1)
        total_sets = int(agg["total_sets"])

        cur.execute(
            "SELECT id, name, workout_date, status, started_at, completed_at "
            "FROM workouts WHERE user_id = %s AND is_template = 0 "
            "ORDER BY workout_date DESC, started_at DESC, id DESC LIMIT 1",
            (user_id,),
        )
        latest_row = cur.fetchone()

    latest_workout = None
    if latest_row:
        latest_workout = get_workout_detail(conn, user_id, int(latest_row["id"]))

    active_workout = get_active_workout(conn, user_id)
    exercises = get_user_exercise_names(conn, user_id)
    prs = get_personal_records(conn, user_id)

    return {
        "total_workouts": total_workouts,
        "workouts_last_7d": workouts_last_7d,
        "total_volume": total_volume,
        "total_sets": total_sets,
        "pr_count": len(prs),
        "latest_workout": latest_workout,
        "active_workout": active_workout,
        "exercises": exercises,
        "top_prs": prs[:4],
    }


def get_workout_history(
    conn: pymysql.connections.Connection,
    user_id: int,
    start_date: str | None = None,
    end_date: str | None = None,
) -> list[dict[str, Any]]:
    sql = (
        "SELECT id, name, status, workout_date, started_at, completed_at, notes "
        "FROM workouts WHERE user_id = %s AND is_template = 0 "
    )
    params: list[Any] = [user_id]
    if start_date:
        sql += "AND workout_date >= %s "
        params.append(start_date)
    if end_date:
        sql += "AND workout_date <= %s "
        params.append(end_date)
    sql += "ORDER BY workout_date DESC, started_at DESC, id DESC"

    with conn.cursor() as cur:
        cur.execute(sql, params)
        workouts = cur.fetchall()
        if not workouts:
            return []

        w_ids = [w["id"] for w in workouts]
        placeholders = ", ".join(["%s"] * len(w_ids))
        cur.execute(
            f"SELECT id, workout_id, name, muscle_group, sort_order "
            f"FROM exercises WHERE user_id = %s AND workout_id IN ({placeholders}) "
            f"ORDER BY sort_order ASC, id ASC",
            [user_id, *w_ids],
        )
        ex_rows = cur.fetchall()

        cur.execute(
            f"SELECT id, workout_id, exercise_id, set_number, weight, reps "
            f"FROM sets WHERE user_id = %s AND workout_id IN ({placeholders}) "
            f"ORDER BY set_number ASC, id ASC",
            [user_id, *w_ids],
        )
        set_rows = cur.fetchall()

    pr_map = _get_pr_map(conn, user_id)
    pr_set_ids = {rec["set_id"] for rec in pr_map.values()}

    sets_by_ex: dict[int, list[dict[str, Any]]] = {}
    vol_by_w: dict[int, float] = {}
    set_count_by_w: dict[int, int] = {}
    for s in set_rows:
        w = _to_float(s["weight"])
        r = int(s["reps"])
        s["weight"] = w
        s["reps"] = r
        s["is_pr_record"] = int(s["id"]) in pr_set_ids
        sets_by_ex.setdefault(s["exercise_id"], []).append(s)
        vol_by_w[s["workout_id"]] = vol_by_w.get(s["workout_id"], 0.0) + w * r
        set_count_by_w[s["workout_id"]] = set_count_by_w.get(s["workout_id"], 0) + 1

    ex_by_w: dict[int, list[dict[str, Any]]] = {}
    for ex in ex_rows:
        ex["sets"] = sets_by_ex.get(ex["id"], [])
        ex_by_w.setdefault(ex["workout_id"], []).append(ex)

    for w in workouts:
        w["workout_date_str"] = _format_date(w["workout_date"])
        w["exercises"] = ex_by_w.get(w["id"], [])
        w["total_volume"] = round(vol_by_w.get(w["id"], 0.0), 1)
        w["total_sets"] = set_count_by_w.get(w["id"], 0)

    return workouts
