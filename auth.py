from __future__ import annotations

from urllib.parse import urlparse
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db
from services import create_user, get_user_by_id, get_user_by_identifier, user_exists

auth_bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Silakan login terlebih dahulu untuk melanjutkan."
login_manager.login_message_category = "warning"


class User(UserMixin):
    def __init__(self, row: dict):
        self.id = int(row["id"])
        self.username = row["username"]
        self.email = row["email"]
        self.created_at = row.get("created_at")


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    try:
        uid = int(user_id)
    except (TypeError, ValueError):
        return None
    row = get_user_by_id(get_db(), uid)
    return User(row) if row else None


def _is_safe_next_url(target: str | None) -> bool:
    if not target:
        return False
    parsed = urlparse(target)
    return not parsed.scheme and not parsed.netloc and target.startswith("/") and not target.startswith("//")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        email = (request.form.get("email") or "").strip().lower()
        password = request.form.get("password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        errors: list[str] = []
        if len(username) < 3 or len(username) > 80:
            errors.append("Username harus antara 3 hingga 80 karakter.")
        if "@" not in email or "." not in email.split("@")[-1]:
            errors.append("Format email tidak valid.")
        if len(password) < 6:
            errors.append("Password minimal 6 karakter.")
        if password != confirm_password:
            errors.append("Konfirmasi password tidak cocok.")

        conn = get_db()
        if not errors:
            conflict = user_exists(conn, username, email)
            if conflict == "username":
                errors.append("Username sudah digunakan.")
            elif conflict == "email":
                errors.append("Email sudah terdaftar.")

        if errors:
            for err in errors:
                flash(err, "error")
            return render_template("register.html", username=username, email=email), 400

        pw_hash = generate_password_hash(password)
        new_id = create_user(conn, username, email, pw_hash)
        row = get_user_by_id(conn, new_id)
        if row:
            login_user(User(row))
        flash("Akun berhasil dibuat! Selamat datang di IronLog.", "success")
        return redirect(url_for("main.dashboard"))

    return render_template("register.html", username="", email="")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":
        identifier = (request.form.get("identifier") or "").strip()
        password = request.form.get("password") or ""
        remember = bool(request.form.get("remember"))

        if not identifier or not password:
            flash("Masukkan username/email dan password.", "error")
            return render_template("login.html", identifier=identifier), 400

        conn = get_db()
        row = get_user_by_identifier(conn, identifier)
        if not row or not check_password_hash(row["password_hash"], password):
            flash("Username/email atau password salah.", "error")
            return render_template("login.html", identifier=identifier), 401

        login_user(User(row), remember=remember)
        flash(f"Selamat datang kembali, {row['username']}!", "success")
        next_url = request.args.get("next") or request.form.get("next")
        if _is_safe_next_url(next_url):
            return redirect(next_url)
        return redirect(url_for("main.dashboard"))

    return render_template("login.html", identifier="")


@auth_bp.route("/logout", methods=["GET", "POST"])
@login_required
def logout():
    logout_user()
    flash("Anda telah keluar dari sesi.", "info")
    return redirect(url_for("auth.login"))
