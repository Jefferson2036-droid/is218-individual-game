"""Flask application factory for Arena Climb."""

from datetime import timedelta
import os

import click
from dotenv import load_dotenv
from flask import Flask, redirect, session, url_for
from flask_login import current_user

from .extensions import csrf, db, login_manager
from .game.progression import rank_name, stars_needed
from .models import LoginSession, Match, User
from .views.account import account_bp
from .views.auth import auth_bp
from .views.dashboard import dashboard_bp
from .views.play import play_bp
from .views.results import results_bp

load_dotenv()


def build_experiment_report() -> list[dict]:
    """Compute aggregate A/B metrics without any personal data."""
    rows = []
    for version in ("A", "B"):
        players = (
            db.session.scalar(
                db.select(db.func.count(User.id)).filter(User.experiment_version == version)
            )
            or 0
        )
        matches_finished = (
            db.session.scalar(
                db.select(db.func.count(Match.id))
                .join(User, Match.user_id == User.id)
                .filter(User.experiment_version == version, Match.status.in_(["won", "lost"]))
            )
            or 0
        )
        sign_ins = (
            db.session.scalar(
                db.select(db.func.count(LoginSession.id))
                .join(User, LoginSession.user_id == User.id)
                .filter(User.experiment_version == version)
            )
            or 0
        )
        avg_matches = (matches_finished / sign_ins) if sign_ins > 0 else 0.0
        rows.append(
            {
                "version": version,
                "players": players,
                "matches_finished": matches_finished,
                "sign_ins": sign_ins,
                "avg_matches_per_signin": avg_matches,
            }
        )
    return rows


def create_app(test_config=None) -> Flask:
    app = Flask(__name__, static_folder="static", template_folder="templates")

    # Base configuration
    secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production-123456789")
    database_url = os.environ.get("DATABASE_URL", "sqlite:///arena.db")
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql://", 1)
    session_lifetime_seconds = int(os.environ.get("SESSION_LIFETIME_SECONDS", "7200"))

    app.config.from_mapping(
        SECRET_KEY=secret_key,
        SQLALCHEMY_DATABASE_URI=database_url,
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        WTF_CSRF_TIME_LIMIT=None,
        PERMANENT_SESSION_LIFETIME=timedelta(seconds=session_lifetime_seconds),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config:
        app.config.update(test_config)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)

    login_manager.login_view = "auth.sign_in"
    login_manager.login_message = "Please sign in to continue. Your session may have expired or been signed out."
    login_manager.login_message_category = "error"

    @login_manager.user_loader
    def load_user(user_id):
        try:
            uid = int(user_id)
        except (TypeError, ValueError):
            return None
        user = db.session.get(User, uid)
        if user is None:
            session.clear()
            return None
        # Verify session auth_version matches user's auth_version
        if session.get("auth_version") != user.auth_version:
            session.clear()
            return None
        return user

    # Context processors for Jinja templates
    @app.context_processor
    def utility_processor():
        return {
            "rank_name": rank_name,
            "stars_needed": stars_needed,
        }

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(account_bp)
    app.register_blueprint(play_bp)
    app.register_blueprint(results_bp)

    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("dashboard.dashboard"))
        return redirect(url_for("auth.sign_in"))

    @app.cli.command("experiment-report")
    def experiment_report_command():
        """Print aggregate A/B experiment stats with no personal data."""
        for row in build_experiment_report():
            click.echo(
                f"Version {row['version']}: "
                f"players={row['players']}, "
                f"matches_finished={row['matches_finished']}, "
                f"avg_matches_per_signin={row['avg_matches_per_signin']:.2f}"
            )

    # Auto-create tables for local/dev environments
    with app.app_context():
        db.create_all()

    return app
