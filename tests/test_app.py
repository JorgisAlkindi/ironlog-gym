from __future__ import annotations

import os
import sys
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app import create_app
from config import Config
from db import create_connection, init_db


TEST_DB_NAME = "gym_tracker_test"


def _test_config() -> dict:
    base = Config()
    return {
        "TESTING": True,
        "SECRET_KEY": "test-secret-key",
        "DB_HOST": base.DB_HOST,
        "DB_USER": base.DB_USER,
        "DB_PASSWORD": base.DB_PASSWORD,
        "DB_PORT": base.DB_PORT,
        "DB_NAME": TEST_DB_NAME,
    }


@pytest.fixture()
def app_instance():
    cfg = _test_config()
    # Drop test database before each test for clean isolation
    server_conn = create_connection(cfg, include_database=False)
    try:
        with server_conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB_NAME}`")
        server_conn.commit()
    finally:
        server_conn.close()

    app = create_app(test_config=cfg, auto_init_db=True)
    yield app

    server_conn = create_connection(cfg, include_database=False)
    try:
        with server_conn.cursor() as cur:
            cur.execute(f"DROP DATABASE IF EXISTS `{TEST_DB_NAME}`")
        server_conn.commit()
    finally:
        server_conn.close()


@pytest.fixture()
def client(app_instance):
    return app_instance.test_client()


def _register_and_login(client, username: str, email: str, password: str = "secret123"):
    resp = client.post(
        "/register",
        data={
            "username": username,
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=False,
    )
    assert resp.status_code == 302
    return resp


def test_init_db_creates_database_and_four_tables(app_instance):
    cfg = _test_config()
    conn = create_connection(cfg, include_database=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SHOW TABLES")
            tables = {list(row.values())[0] for row in cur.fetchall()}
        assert {"users", "workouts", "exercises", "sets"}.issubset(tables)
    finally:
        conn.close()


def test_auth_flow_and_route_protection(client, app_instance):
    for path in ("/", "/programs", "/workout", "/history", "/api/progress?exercise=Squat"):
        res = client.get(path, follow_redirects=False)
        assert res.status_code == 302
        assert "/login" in res.headers["Location"]

    _register_and_login(client, "andi", "andi@example.com", "mypassword1")

    # Verify password is hashed in DB
    conn = create_connection(_test_config(), include_database=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT password_hash FROM users WHERE username = %s", ("andi",))
            row = cur.fetchone()
        assert row is not None
        assert row["password_hash"] != "mypassword1"
        assert len(row["password_hash"]) > 20
    finally:
        conn.close()

    # Duplicate registration rejected (from a fresh unauthenticated client)
    client2 = app_instance.test_client()
    dup = client2.post(
        "/register",
        data={
            "username": "andi",
            "email": "andi2@example.com",
            "password": "mypassword1",
            "confirm_password": "mypassword1",
        },
    )
    assert dup.status_code == 400

    # Logout and invalid login
    out = client.post("/logout", follow_redirects=False)
    assert out.status_code == 302
    assert "/login" in out.headers["Location"]

    bad_login = client.post(
        "/login",
        data={"identifier": "andi", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    good_login = client.post(
        "/login",
        data={"identifier": "andi@example.com", "password": "mypassword1"},
        follow_redirects=False,
    )
    assert good_login.status_code == 302
    assert "/" == good_login.headers["Location"]


def test_program_templates_crud_and_start_session(client):
    _register_and_login(client, "budi", "budi@example.com")

    res = client.post(
        "/programs",
        data={
            "name": "Push Day",
            "notes": "Chest & Shoulders",
            "exercise_name[]": ["Bench Press", "Overhead Press"],
            "muscle_group[]": ["Dada", "Bahu"],
            "target_sets[]": ["4", "3"],
            "target_reps[]": ["6-8", "8-10"],
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Push Day" in res.data
    assert b"Bench Press" in res.data

    conn = create_connection(_test_config(), include_database=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM workouts WHERE name = 'Push Day' AND is_template = 1")
            tpl_id = cur.fetchone()["id"]
    finally:
        conn.close()

    # Edit template
    edit_res = client.post(
        f"/programs/{tpl_id}/edit",
        data={
            "name": "Push Day v2",
            "notes": "Updated",
            "exercise_name[]": ["Bench Press", "Lateral Raise"],
            "muscle_group[]": ["Dada", "Bahu"],
            "target_sets[]": ["4", "3"],
            "target_reps[]": ["6-8", "12-15"],
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200
    assert b"Push Day v2" in edit_res.data
    assert b"Lateral Raise" in edit_res.data

    # Start workout from template
    start_res = client.post(
        "/workout/start",
        data={"template_id": str(tpl_id)},
        follow_redirects=True,
    )
    assert start_res.status_code == 200
    assert b"Push Day v2" in start_res.data
    assert b"Bench Press" in start_res.data

    # Delete template
    del_res = client.post(f"/programs/{tpl_id}/delete", follow_redirects=True)
    assert del_res.status_code == 200


def test_set_logging_pr_detection_and_progressive_overload(client):
    _register_and_login(client, "citra", "citra@example.com")

    # Start first session on 2026-12-01
    r1 = client.post(
        "/workout/start",
        data={"name": "Upper 1", "workout_date": "2026-12-01"},
        follow_redirects=False,
    )
    w1_id = int(r1.headers["Location"].rstrip("/").split("/")[-1])

    ex1 = client.post(
        f"/api/workouts/{w1_id}/exercises",
        json={"name": "Bench Press", "muscle_group": "Dada", "target_reps": "6-8"},
    )
    assert ex1.status_code == 201
    ex1_id = ex1.get_json()["exercise"]["id"]

    # Set 1: 60kg x 8 -> PR
    s1 = client.post(
        f"/api/workouts/{w1_id}/sets",
        json={"exercise_id": ex1_id, "weight": 60, "reps": 8},
    )
    assert s1.status_code == 201
    assert s1.get_json()["is_pr"] is True

    # Set 2: 60kg x 6 -> Not PR
    s2 = client.post(
        f"/api/workouts/{w1_id}/sets",
        json={"exercise_id": ex1_id, "weight": 60, "reps": 6},
    )
    assert s2.status_code == 201
    assert s2.get_json()["is_pr"] is False

    # Set 3: 65kg x 5 -> New PR!
    s3 = client.post(
        f"/api/workouts/{w1_id}/sets",
        json={"exercise_id": ex1_id, "weight": 65, "reps": 5},
    )
    assert s3.status_code == 201
    assert s3.get_json()["is_pr"] is True

    finish = client.post(f"/workout/{w1_id}/finish", follow_redirects=False)
    assert finish.status_code == 302

    # Start second session on 2026-12-08
    r2 = client.post(
        "/workout/start",
        data={"name": "Upper 2", "workout_date": "2026-12-08"},
        follow_redirects=False,
    )
    w2_id = int(r2.headers["Location"].rstrip("/").split("/")[-1])
    ex2 = client.post(
        f"/api/workouts/{w2_id}/exercises",
        json={"name": "Bench Press", "muscle_group": "Dada", "target_reps": "5"},
    )
    ex2_id = ex2.get_json()["exercise"]["id"]
    s4 = client.post(
        f"/api/workouts/{w2_id}/sets",
        json={"exercise_id": ex2_id, "weight": 70, "reps": 5},
    )
    assert s4.status_code == 201
    assert s4.get_json()["is_pr"] is True

    # Progressive overload endpoint
    prog = client.get("/api/progress?exercise=Bench%20Press")
    assert prog.status_code == 200
    points = prog.get_json()["points"]
    assert len(points) == 2
    assert points[0]["date"] == "2026-12-01"
    assert points[0]["max_weight"] == 65.0
    assert points[1]["date"] == "2026-12-08"
    assert points[1]["max_weight"] == 70.0

    # History & PR page
    hist = client.get("/history")
    assert hist.status_code == 200
    assert b"70.0" in hist.data
    assert b"2026-12-08" in hist.data


def test_multi_user_data_isolation(app_instance):
    client_a = app_instance.test_client()
    client_b = app_instance.test_client()

    _register_and_login(client_a, "user_a", "a@example.com")
    _register_and_login(client_b, "user_b", "b@example.com")

    # User A creates template & workout
    client_a.post(
        "/programs",
        data={
            "name": "Rahasia A",
            "notes": "",
            "exercise_name[]": ["Squat"],
            "muscle_group[]": ["Kaki"],
            "target_sets[]": ["4"],
            "target_reps[]": ["5"],
        },
    )
    start_a = client_a.post(
        "/workout/start",
        data={"name": "Sesi A", "workout_date": "2026-12-10"},
        follow_redirects=False,
    )
    w_a_id = int(start_a.headers["Location"].rstrip("/").split("/")[-1])
    ex_a = client_a.post(f"/api/workouts/{w_a_id}/exercises", json={"name": "Squat"})
    ex_a_id = ex_a.get_json()["exercise"]["id"]
    set_a = client_a.post(
        f"/api/workouts/{w_a_id}/sets",
        json={"exercise_id": ex_a_id, "weight": 120, "reps": 5},
    )
    set_a_id = set_a.get_json()["set"]["id"]

    conn = create_connection(_test_config(), include_database=True)
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM workouts WHERE name = 'Rahasia A' AND is_template = 1")
            tpl_a_id = cur.fetchone()["id"]
    finally:
        conn.close()

    # User B cannot access or mutate User A's resources
    assert client_b.get(f"/api/programs/{tpl_a_id}").status_code == 404
    assert client_b.post(
        f"/api/workouts/{w_a_id}/exercises",
        json={"name": "Hack"},
    ).status_code == 404
    assert client_b.post(
        f"/api/workouts/{w_a_id}/sets",
        json={"exercise_id": ex_a_id, "weight": 999, "reps": 1},
    ).status_code == 404
    assert client_b.delete(f"/api/sets/{set_a_id}").status_code == 404
    assert client_b.delete(f"/api/exercises/{ex_a_id}").status_code == 404

    # User B sees empty progress, programs, and history
    prog_b = client_b.get("/api/progress?exercise=Squat").get_json()
    assert prog_b["points"] == []
    assert b"Rahasia A" not in client_b.get("/programs").data
    assert b"Sesi A" not in client_b.get("/history").data
    assert b"120" not in client_b.get("/history").data
