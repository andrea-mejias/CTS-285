"""
DataMan — Flask application factory.

Run (development):   flask --app app run --debug
Run (production):     gunicorn "app:create_app()"
See README.md for configuration.
"""

from __future__ import annotations
import hmac
import logging
import os
import secrets
from datetime import timedelta

from flask import Flask, abort, render_template, request, session
from markupsafe import Markup
from werkzeug.exceptions import HTTPException


def _env_flag(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _load_secret_key(app: Flask) -> str:
    """
    Secret key resolution, in order:
      1. DATAMAN_SECRET_KEY environment variable
      2. instance/secret_key (generated on first run, mode 0600)
    The key signs the session cookie, so it must be stable across restarts and
    shared by all worker processes. It is never hardcoded in source.
    """
    key = os.environ.get("DATAMAN_SECRET_KEY")
    if key:
        return key

    path = os.path.join(app.instance_path, "secret_key")
    try:
        os.makedirs(app.instance_path, exist_ok=True)
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            with open(path, encoding="utf-8") as fh:
                return fh.read().strip()
        key = secrets.token_hex(32)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(key)
        return key
    except OSError as exc:
        raise RuntimeError(
            "No secret key available and instance/ is not writable. "
            "Set the DATAMAN_SECRET_KEY environment variable."
        ) from exc


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__, instance_relative_config=True)

    app.config.update(
        SECRET_KEY=os.environ.get("DATAMAN_SECRET_KEY"),
        SESSION_COOKIE_NAME="dataman_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=_env_flag("DATAMAN_COOKIE_SECURE"),
        PERMANENT_SESSION_LIFETIME=timedelta(days=30),
        MAX_CONTENT_LENGTH=16 * 1024,      # forms here are tiny; reject anything bigger
        JSON_SORT_KEYS=False,
    )
    if test_config:
        app.config.update(test_config)
    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = _load_secret_key(app)

    if not app.debug and not app.testing:
        logging.basicConfig(
            level=os.environ.get("DATAMAN_LOG_LEVEL", "INFO"),
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )

    _register_security(app)
    _register_errors(app)

    from routes import bp
    app.register_blueprint(bp)
    return app


# ---------------------------------------------------------------------------
# CSRF protection, session lifetime, security headers
# ---------------------------------------------------------------------------

def _register_security(app: Flask):

    def csrf_token() -> str:
        token = session.get("_csrf")
        if not token:
            token = secrets.token_urlsafe(32)
            session["_csrf"] = token
        return token

    @app.context_processor
    def _inject_csrf():
        return {
            "csrf_field": lambda: Markup(
                '<input type="hidden" name="csrf_token" value="{}">'.format(csrf_token())
            )
        }

    @app.before_request
    def _before():
        if request.endpoint in (None, "static", "main.healthz"):
            return
        if not session.permanent:            # keep the Memory Bank across browser restarts
            session.permanent = True
        if request.method == "POST":
            sent = request.form.get("csrf_token", "").encode()
            expected = session.get("_csrf", "").encode()
            if not expected or not hmac.compare_digest(sent, expected):
                abort(400, description="Your form had expired. Please go back and try again.")

    @app.after_request
    def _headers(resp):
        resp.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
            "base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
        )
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if app.config["SESSION_COOKIE_SECURE"]:
            resp.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
        return resp


# ---------------------------------------------------------------------------
# Error pages
# ---------------------------------------------------------------------------

def _register_errors(app: Flask):

    @app.errorhandler(HTTPException)
    def _http_error(exc: HTTPException):
        return render_template("error.html", code=exc.code, name=exc.name,
                               description=exc.description), exc.code


if __name__ == "__main__":
    create_app().run(
        host=os.environ.get("HOST", "127.0.0.1"),
        port=int(os.environ.get("PORT", "5000")),
        debug=_env_flag("DATAMAN_DEBUG"),
    )
