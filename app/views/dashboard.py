"""Dashboard blueprint: private player progress and recent matches."""

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from app.extensions import db
from app.game.progression import RANKS, STREAK_BONUS_EVERY, TOP_RANK, rank_name, stars_needed
from app.models import Match

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard", methods=["GET"])
@login_required
def dashboard():
    wins_count = (
        db.session.scalar(
            db.select(db.func.count(Match.id)).filter_by(user_id=current_user.id, status="won")
        )
        or 0
    )
    losses_count = (
        db.session.scalar(
            db.select(db.func.count(Match.id)).filter_by(user_id=current_user.id, status="lost")
        )
        or 0
    )
    recent_matches = (
        db.session.scalars(
            db.select(Match)
            .filter_by(user_id=current_user.id)
            .filter(Match.status.in_(["won", "lost"]))
            .order_by(Match.finished_at.desc(), Match.id.desc())
            .limit(10)
        )
        .all()
    )

    need = stars_needed(current_user.rank)
    next_rank = rank_name(current_user.rank + 1) if need is not None else None
    after_next_rank = (
        rank_name(current_user.rank + 2)
        if need is not None and current_user.rank + 1 < TOP_RANK
        else None
    )
    stars_remaining = max(0, need - current_user.stars) if need is not None else 0

    return render_template(
        "dashboard.html",
        user=current_user,
        wins_count=wins_count,
        losses_count=losses_count,
        recent_matches=recent_matches,
        current_rank_name=rank_name(current_user.rank),
        stars_needed=need,
        stars_remaining=stars_remaining,
        next_rank_name=next_rank,
        after_next_rank_name=after_next_rank,
        rank_ladder=RANKS,
        streak_bonus_every=STREAK_BONUS_EVERY,
    )
