"""GreenLeaf Grocers - Inventory & Sales Management System (Flask + SQLite)."""
import os
import secrets

from flask import Flask, abort, request, session

from . import database

__version__ = "1.0.0"


def create_app(config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.update(
        SECRET_KEY=os.environ.get("SECRET_KEY", "dev-only-change-me"),
        DATABASE=os.path.join(app.instance_path, "greenleaf.db"),
        CSRF_ENABLED=True,
        AUTO_SEED=os.environ.get("AUTO_SEED") == "1",
        MAX_CONTENT_LENGTH=2 * 1024 * 1024,           # 2 MB upload cap
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )
    if config:
        app.config.update(config)
    os.makedirs(app.instance_path, exist_ok=True)
    database.init_app(app)

    if app.config["AUTO_SEED"] and not os.path.exists(app.config["DATABASE"]):
        from seed_data import seed
        seed(app.config["DATABASE"])

    from .routes import bp
    app.register_blueprint(bp)

    def csrf_token():
        if "_csrf" not in session:
            session["_csrf"] = secrets.token_hex(16)
        return session["_csrf"]

    @app.before_request
    def csrf_protect():
        if app.config["CSRF_ENABLED"] and request.method == "POST":
            if not secrets.compare_digest(request.form.get("_csrf", ""), session.get("_csrf", "-")):
                abort(400, "Invalid or missing CSRF token. Reload the page and try again.")

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["app_version"] = __version__

    @app.errorhandler(400)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def friendly_error(e):
        code = getattr(e, "code", 500)
        msg = getattr(e, "description", "Something went wrong.") if code != 500 else "Something went wrong on our side."
        from flask import render_template
        return render_template("error.html", code=code, message=msg), code

    return app
