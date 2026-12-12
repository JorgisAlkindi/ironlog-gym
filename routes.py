from __future__ import annotations

from datetime import date
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from db import get_db
from services import (
    add_exercise_to_workout,
    create_template,
    delete_set,
    delete_template,
    delete_workout,
    finish_workout,
    get_active_workout,
    get_all_known_exercise_names,
    get_dashboard_summary,
    get_exercise_progress,
    get_personal_records,
    get_template,
    get_workout_detail,
    get_workout_history,
    list_templates,
    log_set,
    remove_exercise_from_workout,
    seed_starter_ppl,
    start_workout,
    update_template,
)

main_bp = Blueprint("main", __name__)


def _parse_exercises_from_form(form) -> list[dict]:
    names = form.getlist("exercise_name[]")
    muscles = form.getlist("muscle_group[]")
    sets_list = form.getlist("target_sets[]")
    reps_list = form.getlist("target_reps[]")

    exercises: list[dict] = []
    for idx, raw_name in enumerate(names):
        name = (raw_name or "").strip()
        if not name:
            continue
        muscle = (muscles[idx] if idx < len(muscles) else "").strip()
        try:
            t_sets = max(1, int(sets_list[idx] if idx < len(sets_list) else 3))
        except (TypeError, ValueError):
            t_sets = 3
        t_reps = (reps_list[idx] if idx < len(reps_list) else "8-12").strip() or "8-12"
        exercises.append(
            {
                "name": name,
                "muscle_group": muscle,
                "target_sets": t_sets,
                "target_reps": t_reps,
            }
        )
    return exercises


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@main_bp.route("/")
@login_required
def dashboard():
    conn = get_db()
    summary = get_dashboard_summary(conn, current_user.id)
    templates = list_templates(conn, current_user.id)
    default_exercise = summary["exercises"][0] if summary["exercises"] else ""
    initial_progress = (
        get_exercise_progress(conn, current_user.id, default_exercise)
        if default_exercise
        else []
    )
    return render_template(
        "dashboard.html",
        summary=summary,
        templates=templates,
        default_exercise=default_exercise,
        initial_progress=initial_progress,
    )


@main_bp.route("/api/progress")
@login_required
def api_progress():
    exercise = (request.args.get("exercise") or "").strip()
    if not exercise:
        return jsonify({"exercise": "", "points": []})
    conn = get_db()
    points = get_exercise_progress(conn, current_user.id, exercise)
    return jsonify({"exercise": exercise, "points": points})


# ---------------------------------------------------------------------------
# Manajemen Program Latihan (Split Templates)
# ---------------------------------------------------------------------------

@main_bp.route("/programs", methods=["GET", "POST"])
@login_required
def programs():
    conn = get_db()
    if request.method == "POST":
        name = (request.form.get("name") or "").strip()
        notes = (request.form.get("notes") or "").strip()
        exercises = _parse_exercises_from_form(request.form)

        if not name:
            flash("Nama program split wajib diisi.", "error")
            return redirect(url_for("main.programs"))
        if not exercises:
            flash("Tambahkan minimal 1 gerakan ke dalam template.", "error")
            return redirect(url_for("main.programs"))

        create_template(conn, current_user.id, name, notes, exercises)
        flash(f"Program '{name}' berhasil disimpan.", "success")
        return redirect(url_for("main.programs"))

    templates = list_templates(conn, current_user.id)
    known_exercises = get_all_known_exercise_names(conn, current_user.id)
    return render_template(
        "programs.html",
        templates=templates,
        known_exercises=known_exercises,
    )


@main_bp.route("/programs/starter", methods=["POST"])
@login_required
def create_starter_programs():
    conn = get_db()
    seed_starter_ppl(conn, current_user.id)
    flash("Template bawaan Push, Pull, dan Legs berhasil ditambahkan.", "success")
    return redirect(url_for("main.programs"))


@main_bp.route("/api/programs/<int:template_id>")
@login_required
def api_get_program(template_id: int):
    conn = get_db()
    tpl = get_template(conn, current_user.id, template_id)
    if not tpl:
        return jsonify({"error": "Program tidak ditemukan."}), 404
    return jsonify(tpl)


@main_bp.route("/programs/<int:template_id>/edit", methods=["POST"])
@login_required
def edit_program(template_id: int):
    conn = get_db()
    name = (request.form.get("name") or "").strip()
    notes = (request.form.get("notes") or "").strip()
    exercises = _parse_exercises_from_form(request.form)

    if not name or not exercises:
        flash("Nama program dan minimal 1 gerakan wajib diisi.", "error")
        return redirect(url_for("main.programs"))

    ok = update_template(conn, current_user.id, template_id, name, notes, exercises)
    if not ok:
        flash("Program tidak ditemukan.", "error")
        return redirect(url_for("main.programs"))

    flash(f"Program '{name}' berhasil diperbarui.", "success")
    return redirect(url_for("main.programs"))


@main_bp.route("/programs/<int:template_id>/delete", methods=["POST"])
@login_required
def remove_program(template_id: int):
    conn = get_db()
    ok = delete_template(conn, current_user.id, template_id)
    if ok:
        flash("Program latihan dihapus.", "info")
    else:
        flash("Program tidak ditemukan.", "error")
    return redirect(url_for("main.programs"))


# ---------------------------------------------------------------------------
# Sesi Latihan Aktif
# ---------------------------------------------------------------------------

@main_bp.route("/workout")
@login_required
def workout_hub():
    conn = get_db()
    active = get_active_workout(conn, current_user.id)
    if active:
        return redirect(url_for("main.workout_session", workout_id=active["id"]))

    templates = list_templates(conn, current_user.id)
    return render_template(
        "active_workout.html",
        workout=None,
        templates=templates,
        known_exercises=get_all_known_exercise_names(conn, current_user.id),
        today=date.today().isoformat(),
    )


@main_bp.route("/workout/start", methods=["POST"])
@login_required
def start_workout_route():
    conn = get_db()
    template_id_raw = request.form.get("template_id")
    name = (request.form.get("name") or "").strip()
    workout_date = (request.form.get("workout_date") or "").strip() or None

    template_id: int | None = None
    if template_id_raw:
        try:
            template_id = int(template_id_raw)
        except ValueError:
            flash("Template tidak valid.", "error")
            return redirect(url_for("main.workout_hub"))

    try:
        workout_id = start_workout(
            conn,
            current_user.id,
            name=name or None,
            template_id=template_id,
            workout_date=workout_date,
        )
    except ValueError as exc:
        flash(str(exc), "error")
        return redirect(url_for("main.workout_hub"))

    flash("Sesi latihan dimulai! Catat set Anda.", "success")
    return redirect(url_for("main.workout_session", workout_id=workout_id))


@main_bp.route("/workout/<int:workout_id>")
@login_required
def workout_session(workout_id: int):
    conn = get_db()
    workout = get_workout_detail(conn, current_user.id, workout_id)
    if not workout:
        flash("Sesi latihan tidak ditemukan.", "error")
        return redirect(url_for("main.workout_hub"))

    templates = list_templates(conn, current_user.id)
    return render_template(
        "active_workout.html",
        workout=workout,
        templates=templates,
        known_exercises=get_all_known_exercise_names(conn, current_user.id),
        today=date.today().isoformat(),
    )


@main_bp.route("/api/workouts/<int:workout_id>/exercises", methods=["POST"])
@login_required
def api_add_exercise(workout_id: int):
    data = request.get_json(silent=True) or request.form
    name = (data.get("name") or "").strip()
    muscle_group = (data.get("muscle_group") or "").strip()
    try:
        target_sets = max(1, int(data.get("target_sets") or 3))
    except (TypeError, ValueError):
        target_sets = 3
    target_reps = (data.get("target_reps") or "8-12").strip()

    if not name:
        return jsonify({"error": "Nama gerakan wajib diisi."}), 400

    conn = get_db()
    ex = add_exercise_to_workout(
        conn,
        current_user.id,
        workout_id,
        name=name,
        muscle_group=muscle_group,
        target_sets=target_sets,
        target_reps=target_reps,
    )
    if not ex:
        return jsonify({"error": "Sesi latihan tidak ditemukan."}), 404
    return jsonify({"exercise": ex}), 201


@main_bp.route("/api/exercises/<int:exercise_id>", methods=["DELETE"])
@login_required
def api_remove_exercise(exercise_id: int):
    conn = get_db()
    ok = remove_exercise_from_workout(conn, current_user.id, exercise_id)
    if not ok:
        return jsonify({"error": "Gerakan tidak ditemukan."}), 404
    return jsonify({"deleted": True})


@main_bp.route("/api/workouts/<int:workout_id>/sets", methods=["POST"])
@login_required
def api_log_set(workout_id: int):
    data = request.get_json(silent=True) or request.form
    try:
        exercise_id = int(data.get("exercise_id"))
        weight = float(data.get("weight"))
        reps = int(data.get("reps"))
    except (TypeError, ValueError):
        return jsonify({"error": "Input set, beban (kg), dan repetisi harus berupa angka valid."}), 400

    conn = get_db()
    try:
        created = log_set(conn, current_user.id, workout_id, exercise_id, weight, reps)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    if not created:
        return jsonify({"error": "Gerakan atau sesi latihan tidak ditemukan."}), 404

    workout = get_workout_detail(conn, current_user.id, workout_id)
    return jsonify(
        {
            "set": created,
            "is_pr": created["is_pr"],
            "total_sets": workout["total_sets"] if workout else 0,
            "total_volume": workout["total_volume"] if workout else 0,
        }
    ), 201


@main_bp.route("/api/sets/<int:set_id>", methods=["DELETE"])
@login_required
def api_delete_set(set_id: int):
    conn = get_db()
    ok = delete_set(conn, current_user.id, set_id)
    if not ok:
        return jsonify({"error": "Set tidak ditemukan."}), 404
    return jsonify({"deleted": True})


@main_bp.route("/workout/<int:workout_id>/finish", methods=["POST"])
@login_required
def finish_workout_route(workout_id: int):
    conn = get_db()
    notes = (request.form.get("notes") or "").strip() or None
    ok = finish_workout(conn, current_user.id, workout_id, notes=notes)
    if not ok:
        flash("Sesi latihan tidak ditemukan.", "error")
        return redirect(url_for("main.workout_hub"))
    flash("Latihan selesai! Progres tersimpan ke riwayat Anda.", "success")
    return redirect(url_for("main.history"))


@main_bp.route("/workout/<int:workout_id>/delete", methods=["POST"])
@login_required
def delete_workout_route(workout_id: int):
    conn = get_db()
    ok = delete_workout(conn, current_user.id, workout_id)
    if ok:
        flash("Sesi latihan dihapus.", "info")
    else:
        flash("Sesi latihan tidak ditemukan.", "error")
    return redirect(url_for("main.history"))


# ---------------------------------------------------------------------------
# Riwayat & Rekor Pribadi (PR)
# ---------------------------------------------------------------------------

@main_bp.route("/history")
@login_required
def history():
    conn = get_db()
    start_date = (request.args.get("start_date") or "").strip() or None
    end_date = (request.args.get("end_date") or "").strip() or None

    workouts = get_workout_history(conn, current_user.id, start_date=start_date, end_date=end_date)
    personal_records = get_personal_records(conn, current_user.id)
    return render_template(
        "history.html",
        workouts=workouts,
        personal_records=personal_records,
        start_date=start_date or "",
        end_date=end_date or "",
    )
