from __future__ import annotations

import hmac
import secrets
from flask import Flask, abort, jsonify, request, session

from auth import auth_bp, login_manager
from config import Config
from db import close_db, init_db
from routes import main_bp


def create_app(test_config: dict | None = None, auto_init_db: bool = True) -> Flask:
    app = Flask(__name__)
    app.config.from_object(Config())
    if test_config:
        app.config.update(test_config)

    if auto_init_db:
        init_db(app.config)

    login_manager.init_app(app)
    app.teardown_appcontext(close_db)

    def generate_csrf_token() -> str:
        token = session.get("_csrf_token")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf_token"] = token
        return token

    app.jinja_env.globals["csrf_token"] = generate_csrf_token

    @app.before_request
    def csrf_protect() -> None:
        if app.config.get("TESTING"):
            return
        if request.method in ("POST", "PUT", "PATCH", "DELETE"):
            expected = session.get("_csrf_token")
            submitted = (
                request.form.get("csrf_token")
                or request.headers.get("X-CSRF-Token")
                or ""
            )
            if not expected or not hmac.compare_digest(str(expected), str(submitted)):
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Sesi formulir kadaluarsa. Silakan muat ulang halaman."}), 400
                abort(400, description="CSRF token invalid atau kadaluarsa.")

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(
        host="0.0.0.0",
        port=int(application.config["PORT"]),
        debug=bool(application.config["FLASK_DEBUG"]),
    )
