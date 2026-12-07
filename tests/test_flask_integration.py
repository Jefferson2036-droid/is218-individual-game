"""Integration tests using the Flask test client and SQLite."""

from datetime import timedelta
import time

from sqlalchemy import create_engine, text

from app import create_app
from app.extensions import db
from app.models import Match, Round, User
from tests.conftest import FixedRng
from tests.helpers import sign_in, sign_out, sign_up


def test_sign_up_creates_account_and_assigns_experiment_version(client, app):
    res = sign_up(client, username="alice", password="securepassword1")
    assert res.status_code == 200
    assert b"ARENA" in res.data or b"Play" in res.data

    with app.app_context():
        user = db.session.scalar(db.select(User).filter_by(username="alice"))
        assert user is not None
        assert user.rank == 0
        assert user.stars == 0
        assert user.streak == 0
        assert user.auth_version == 1
        assert user.experiment_version in ("A", "B")


def test_duplicate_username_is_rejected(client):
    res1 = sign_up(client, username="bob", password="password123")
    assert res1.status_code == 200

    sign_out(client)

    res2 = sign_up(client, username="bob", password="differentpassword")
    assert res2.status_code == 200
    assert b"Username already taken" in res2.data


def test_wrong_password_is_rejected(client):
    sign_up(client, username="carol", password="correctpassword")
    sign_out(client)

    res = sign_in(client, username="carol", password="wrongpassword")
    assert res.status_code == 200
    assert b"Invalid username or password" in res.data


def test_full_match_plays_and_saves_result(client, app):
    sign_up(client, username="david", password="password123")

    # Start a match
    start_res = client.post("/play/start")
    assert start_res.status_code == 200
    match_id = start_res.json["match_id"]

    # Play rounds until match is over (3 round wins for player or cpu)
    # Against Recruit (rank 0), let's keep playing until finished
    over = False
    rounds_count = 0
    while not over:
        rounds_count += 1
        pick_res = client.post(f"/play/{match_id}/pick", json={"pick": "knight"})
        assert pick_res.status_code == 200
        data = pick_res.json
        over = data["over"]

    assert over
    assert data["score"]["you"] == 3 or data["score"]["cpu"] == 3

    with app.app_context():
        match = db.session.get(Match, match_id)
        assert match.status in ("won", "lost")
        assert match.finished_at is not None
        assert len(match.rounds) == rounds_count

        user = db.session.scalar(db.select(User).filter_by(username="david"))
        if match.status == "won":
            assert user.stars >= 1
            assert match.stars_change >= 1
        else:
            assert user.stars == 0
            assert match.stars_change == 0


def test_abandoned_match_is_not_counted_in_results(client, app):
    sign_up(client, username="eva", password="password123")

    # Start a match and play only 1 round
    start_res = client.post("/play/start")
    match_id = start_res.json["match_id"]

    pick_res = client.post(f"/play/{match_id}/pick", json={"pick": "archer"})
    assert pick_res.status_code == 200
    assert pick_res.json["over"] is False

    # Check results page
    results_res = client.get("/results")
    assert results_res.status_code == 200
    # Abandoned match must not be listed in saved results
    assert f"MATCH #{match_id}" not in results_res.text
    assert b"NO MATCHES YET" in results_res.data


def test_client_sent_result_field_is_ignored(client, app):
    sign_up(client, username="frank", password="password123")

    start_res = client.post("/play/start")
    match_id = start_res.json["match_id"]

    # Client maliciously sends {"pick": "knight", "result": "win", "winner": "you"}
    # The server MUST decide the round solely from picks!
    pick_res = client.post(
        f"/play/{match_id}/pick",
        json={"pick": "knight", "result": "win", "winner": "you", "score": {"you": 3, "cpu": 0}},
    )
    assert pick_res.status_code == 200
    data = pick_res.json
    round_info = data["round"]

    # Verify server calculated outcome correctly:
    # If cpu picked archer -> win; if cpu picked wizard -> lose; if cpu picked knight -> tie
    cpu_pick = round_info["cpu_pick"]
    if cpu_pick == "archer":
        assert round_info["outcome"] == "win"
    elif cpu_pick == "wizard":
        assert round_info["outcome"] == "lose"
    else:
        assert round_info["outcome"] == "tie"


def test_two_user_isolation_another_user_cannot_open_my_match(client, app):
    # User 1 creates a match
    sign_up(client, username="user1", password="password123")
    start_res = client.post("/play/start")
    match1_id = start_res.json["match_id"]
    sign_out(client)

    # User 2 logs in and tries to access User 1's match
    sign_up(client, username="user2", password="password123")

    # User 2 tries to submit pick on User 1's match -> 404
    pick_res = client.post(f"/play/{match1_id}/pick", json={"pick": "wizard"})
    assert pick_res.status_code == 404

    # User 2 tries to access User 1's match result -> 404
    detail_res = client.get(f"/results/{match1_id}")
    assert detail_res.status_code == 404


def test_saved_result_reopens_after_sign_out_and_back_in(client, app):
    sign_up(client, username="grace", password="password123")

    # Finish a match
    start_res = client.post("/play/start")
    match_id = start_res.json["match_id"]
    while True:
        res = client.post(f"/play/{match_id}/pick", json={"pick": "wizard"})
        if res.json["over"]:
            break

    # Sign out
    sign_out(client)

    # Attempting to access results while logged out redirects to sign in
    unauth_res = client.get("/results")
    assert unauth_res.status_code == 302
    assert "/sign-in" in unauth_res.headers["Location"]

    # Sign back in
    sign_in(client, username="grace", password="password123")

    # Results list should show the finished match
    results_res = client.get("/results")
    assert results_res.status_code == 200
    assert f"/results/{match_id}" in results_res.text

    # Detail page should reopen the match
    detail_res = client.get(f"/results/{match_id}")
    assert detail_res.status_code == 200
    assert f"MATCH #{match_id}" in detail_res.text
    assert b"ROUND BREAKDOWN" in detail_res.data


def test_invalid_pick_returns_400_with_helpful_message(client):
    sign_up(client, username="helen", password="password123")
    start_res = client.post("/play/start")
    match_id = start_res.json["match_id"]

    res = client.post(f"/play/{match_id}/pick", json={"pick": "dragon"})
    assert res.status_code == 400
    assert "Invalid pick" in res.json["error"]

    res_empty = client.post(f"/play/{match_id}/pick", json={})
    assert res_empty.status_code == 400
    assert "Invalid pick" in res_empty.json["error"]


def test_next_parameter_ignores_offsite_urls(client):
    sign_up(client, username="redirect_test_user", password="password123")
    sign_out(client)

    for bad_next in ("https://example.com", "https://x", "//evil.com", r"/\evil.com"):
        res = client.post(
            f"/sign-in?next={bad_next}",
            data={"username": "redirect_test_user", "password": "password123"},
            follow_redirects=False,
        )
        assert res.status_code == 302
        assert res.headers["Location"].endswith("/dashboard")
        assert "example.com" not in res.headers["Location"]
        assert "evil.com" not in res.headers["Location"]
        sign_out(client)

    # Safe relative path is allowed
    res_safe = client.post(
        "/sign-in?next=/account",
        data={"username": "redirect_test_user", "password": "password123"},
        follow_redirects=False,
    )
    assert res_safe.status_code == 302
    assert res_safe.headers["Location"].endswith("/account")


def test_sign_out_is_post_only(client):
    sign_up(client, username="post_signout_user", password="password123")
    # GET /sign-out should be 405 Method Not Allowed
    get_res = client.get("/sign-out")
    assert get_res.status_code == 405

    # POST /sign-out should succeed and redirect to /sign-in
    post_res = client.post("/sign-out", follow_redirects=False)
    assert post_res.status_code == 302
    assert post_res.headers["Location"].endswith("/sign-in")


def test_pick_without_csrf_token_header_is_rejected_when_csrf_enabled():
    import re
    from app import create_app
    from app.extensions import db
    from app.models import Match, User, now_utc

    csrf_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": True,
            "SECRET_KEY": "csrf-test-secret-key",
        }
    )

    with csrf_app.app_context():
        db.create_all()
        with csrf_app.test_client() as csrf_client:
            # 1. Fetch sign-up page to get CSRF token from HTML
            get_res = csrf_client.get("/sign-up")
            assert get_res.status_code == 200
            token_match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', get_res.text)
            assert token_match is not None
            token = token_match.group(1)

            # 2. Sign up with CSRF token
            signup_res = csrf_client.post(
                "/sign-up",
                data={"username": "csrf_player", "password": "password123", "csrf_token": token},
                follow_redirects=True,
            )
            assert signup_res.status_code == 200

            # 3. Create a match in the database for this user
            user = db.session.scalar(db.select(User).filter_by(username="csrf_player"))
            match = Match(
                user_id=user.id,
                status="in_progress",
                you=0,
                cpu=0,
                started_at=now_utc(),
            )
            db.session.add(match)
            db.session.commit()
            match_id = match.id

            # 4. Attempt pick WITHOUT X-CSRFToken header -> MUST BE REJECTED with 400
            pick_res_no_csrf = csrf_client.post(
                f"/play/{match_id}/pick",
                json={"pick": "knight"},
            )
            assert pick_res_no_csrf.status_code == 400

            # 5. Fetch a page to get the valid token for the session and send with X-CSRFToken header -> MUST SUCCEED
            play_page = csrf_client.get("/play")
            meta_token_match = re.search(r'name="csrf-token"\s+content="([^"]+)"', play_page.text)
            assert meta_token_match is not None
            header_token = meta_token_match.group(1)

            pick_res_with_csrf = csrf_client.post(
                f"/play/{match_id}/pick",
                json={"pick": "knight"},
                headers={"X-CSRFToken": header_token},
            )
            assert pick_res_with_csrf.status_code == 200
        db.session.remove()
        db.drop_all()


def test_sign_in_lands_on_dashboard(client):
    sign_up(client, username="dash_lander", password="password123")
    sign_out(client)

    res = client.post(
        "/sign-in",
        data={"username": "dash_lander", "password": "password123"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert res.headers["Location"].endswith("/dashboard")


def test_dashboard_empty_state_recent_10_and_isolation(client, app):
    sign_up(client, username="dash_user1", password="password123")

    # Empty state for brand-new player
    empty_res = client.get("/dashboard")
    assert empty_res.status_code == 200
    assert "No matches yet" in empty_res.text
    assert "PLAY FIRST MATCH" in empty_res.text

    # Play 12 finished matches and 1 abandoned match
    finished_ids = []
    for _ in range(12):
        mid = client.post("/play/start").json["match_id"]
        while True:
            r = client.post(f"/play/{mid}/pick", json={"pick": "wizard"})
            if r.json["over"]:
                break
        finished_ids.append(mid)

    abandoned_id = client.post("/play/start").json["match_id"]
    client.post(f"/play/{abandoned_id}/pick", json={"pick": "knight"})

    dash_res = client.get("/dashboard")
    assert dash_res.status_code == 200
    assert "RECENT MATCHES" in dash_res.text
    # Last 10 finished matches appear; oldest 2 and abandoned match do not
    for mid in finished_ids[2:]:
        assert f"/results/{mid}" in dash_res.text
    for mid in finished_ids[:2]:
        assert f"/results/{mid}" not in dash_res.text
    assert f"/results/{abandoned_id}" not in dash_res.text

    # Second user cannot see User 1's dashboard data or matches
    sign_out(client)
    sign_up(client, username="dash_user2", password="password123")
    dash2_res = client.get("/dashboard")
    assert dash2_res.status_code == 200
    assert "No matches yet" in dash2_res.text
    for mid in finished_ids:
        assert f"/results/{mid}" not in dash2_res.text


def test_display_name_validation_and_visibility(client, app):
    sign_up(client, username="name_tester", password="password123")

    # Blank display name rejected
    blank_res = client.post(
        "/account",
        data={"form_type": "display_name", "display_name": "   "},
        follow_redirects=True,
    )
    assert blank_res.status_code == 200
    assert "Display name cannot be blank" in blank_res.text

    # Too long (>20 chars) display name rejected
    long_res = client.post(
        "/account",
        data={"form_type": "display_name", "display_name": "A" * 21},
        follow_redirects=True,
    )
    assert long_res.status_code == 200
    assert "between 1 and 20 characters" in long_res.text

    # Valid trimmed display name accepted and shown on dashboard + battle screen
    ok_res = client.post(
        "/account",
        data={"form_type": "display_name", "display_name": "  Sir Jeff  "},
        follow_redirects=True,
    )
    assert ok_res.status_code == 200
    assert "Display name updated" in ok_res.text

    with app.app_context():
        user = db.session.scalar(db.select(User).filter_by(username="name_tester"))
        assert user.display_name == "Sir Jeff"

    dash_res = client.get("/dashboard")
    assert "SIR JEFF&#39;S CLIMB" in dash_res.text or "SIR JEFF'S CLIMB" in dash_res.text

    play_res = client.get("/play")
    assert "Sir Jeff" in play_res.text


def test_password_change_validation_and_revokes_other_sessions(tmp_path):
    pw_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'pw.db'}",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "pw-test-secret-key",
        }
    )

    c1 = pw_app.test_client()
    c2 = pw_app.test_client()

    sign_up(c1, username="pw_hero", password="password123")
    sign_in(c2, username="pw_hero", password="password123")
    assert c1.get("/dashboard").status_code == 200
    assert c2.get("/dashboard").status_code == 200

    # Wrong current password -> error, nothing changes
    wrong_res = c1.post(
        "/account",
        data={
            "form_type": "password",
            "current_password": "wrongpassword",
            "new_password": "newpassword99",
            "confirm_password": "newpassword99",
        },
        follow_redirects=True,
    )
    assert wrong_res.status_code == 200
    assert "current password" in wrong_res.text.lower()
    assert c2.get("/dashboard").status_code == 200

    # Too-short new password (<8 chars) -> rejected
    short_res = c1.post(
        "/account",
        data={
            "form_type": "password",
            "current_password": "password123",
            "new_password": "short",
            "confirm_password": "short",
        },
        follow_redirects=True,
    )
    assert short_res.status_code == 200
    assert "at least 8 characters" in short_res.text

    # Valid password change -> c1 stays signed in, c2 is signed out
    ok_res = c1.post(
        "/account",
        data={
            "form_type": "password",
            "current_password": "password123",
            "new_password": "newpassword99",
            "confirm_password": "newpassword99",
        },
        follow_redirects=True,
    )
    assert ok_res.status_code == 200
    assert "Password updated" in ok_res.text
    assert c1.get("/dashboard").status_code == 200

    c2_redir = c2.get("/dashboard", follow_redirects=False)
    assert c2_redir.status_code == 302
    assert "/sign-in" in c2_redir.headers["Location"]
    c2_msg = c2.get("/dashboard", follow_redirects=True)
    assert "SIGN IN" in c2_msg.text
    assert "RECENT MATCHES" not in c2_msg.text

    # Old password fails, new password works
    sign_out(c1)
    old_login = sign_in(c1, username="pw_hero", password="password123")
    assert "Invalid username or password" in old_login.text
    new_login = sign_in(c1, username="pw_hero", password="newpassword99")
    assert "PW_HERO" in new_login.text


def test_expired_session_redirects_to_sign_in(tmp_path):
    exp_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'exp.db'}",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "expiry-test-secret-key",
            "PERMANENT_SESSION_LIFETIME": timedelta(seconds=1),
        }
    )
    exp_client = exp_app.test_client()
    sign_up(exp_client, username="exp_user", password="password123")
    assert exp_client.get("/dashboard").status_code == 200

    time.sleep(2.2)

    res = exp_client.get("/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/sign-in" in res.headers["Location"]

    followed = exp_client.get("/dashboard", follow_redirects=True)
    assert "SIGN IN" in followed.text
    assert "Please sign in" in followed.text
    assert "EXP_USER" not in followed.text


def test_repeated_round_and_final_pick_are_idempotent():
    idem_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "idem-test-secret-key",
            "RNG": FixedRng(index=0),  # CPU always picks knight
        }
    )
    with idem_app.app_context():
        db.create_all()
        with idem_app.test_client() as idem_client:
            sign_up(idem_client, username="idem_user", password="password123")
            match_id = idem_client.post("/play/start").json["match_id"]

            # Round 1 sent twice
            r1_first = idem_client.post(f"/play/{match_id}/pick", json={"pick": "wizard", "round": 1})
            assert r1_first.status_code == 200
            r1_second = idem_client.post(f"/play/{match_id}/pick", json={"pick": "knight", "round": 1})
            assert r1_second.status_code == 200
            assert r1_second.json["round"] == r1_first.json["round"]
            assert r1_second.json["score"] == {"you": 1, "cpu": 0}

            match = db.session.get(Match, match_id)
            assert len(match.rounds) == 1

            # Round 2
            r2 = idem_client.post(f"/play/{match_id}/pick", json={"pick": "wizard", "round": 2})
            assert r2.status_code == 200
            assert r2.json["score"] == {"you": 2, "cpu": 0}

            # Final round (3) sent twice -> match ends and stars change ONCE
            r3_first = idem_client.post(f"/play/{match_id}/pick", json={"pick": "wizard", "round": 3})
            assert r3_first.status_code == 200
            assert r3_first.json["over"] is True
            assert r3_first.json["won"] is True
            assert r3_first.json["stars_change"] == 1
            assert r3_first.json["player"]["stars"] == 1

            r3_second = idem_client.post(f"/play/{match_id}/pick", json={"pick": "wizard", "round": 3})
            assert r3_second.status_code == 200
            assert r3_second.json["over"] is True
            assert r3_second.json["stars_change"] == 1
            assert r3_second.json["player"]["stars"] == 1

            user = db.session.scalar(db.select(User).filter_by(username="idem_user"))
            assert user.stars == 1
            assert len(db.session.get(Match, match_id).rounds) == 3
        db.session.remove()
        db.drop_all()


def test_concurrent_duplicate_round_integrity_error_returns_stored_round(tmp_path):
    db_file = tmp_path / "race.db"
    db_uri = f"sqlite:///{db_file}"
    race_app = create_app(
        {
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": db_uri,
            "WTF_CSRF_ENABLED": False,
            "SECRET_KEY": "race-test-secret-key",
            "RNG": FixedRng(index=0),
        }
    )

    with race_app.app_context():
        db.create_all()
        with race_app.test_client() as race_client:
            sign_up(race_client, username="race_user", password="password123")
            match_id = race_client.post("/play/start").json["match_id"]

            # Simulate another worker committing round 1 right before this request commits
            original_commit = db.session.commit
            injected = {"done": False}

            def racing_commit():
                if not injected["done"]:
                    injected["done"] = True
                    other_engine = create_engine(db_uri)
                    with other_engine.begin() as conn:
                        conn.execute(
                            text(
                                "INSERT INTO rounds (match_id, n, player_pick, cpu_pick, outcome, predicted, created_at) "
                                "VALUES (:mid, 1, 'wizard', 'knight', 'win', NULL, CURRENT_TIMESTAMP)"
                            ),
                            {"mid": match_id},
                        )
                        conn.execute(
                            text("UPDATE matches SET you = 1 WHERE id = :mid"),
                            {"mid": match_id},
                        )
                    other_engine.dispose()
                return original_commit()

            db.session.commit = racing_commit
            try:
                res = race_client.post(f"/play/{match_id}/pick", json={"pick": "wizard", "round": 1})
            finally:
                db.session.commit = original_commit

            assert res.status_code == 200
            assert res.json["round"]["n"] == 1
            assert res.json["round"]["player_pick"] == "wizard"
            assert res.json["round"]["cpu_pick"] == "knight"
            assert res.json["score"] == {"you": 1, "cpu": 0}

            rounds = db.session.scalars(db.select(Round).filter_by(match_id=match_id)).all()
            assert len(rounds) == 1
        db.session.remove()
        db.drop_all()


def test_experiment_report_cli_prints_aggregate_counts_only(app, client):
    sign_up(client, username="exp_alpha", password="password123")
    with app.app_context():
        u1 = db.session.scalar(db.select(User).filter_by(username="exp_alpha"))
        u1.experiment_version = "A"
        db.session.commit()
    mid = client.post("/play/start").json["match_id"]
    while True:
        if client.post(f"/play/{mid}/pick", json={"pick": "wizard"}).json["over"]:
            break
    sign_out(client)
    sign_in(client, username="exp_alpha", password="password123")
    sign_out(client)

    sign_up(client, username="exp_beta", password="password123")
    with app.app_context():
        u2 = db.session.scalar(db.select(User).filter_by(username="exp_beta"))
        u2.experiment_version = "B"
        db.session.commit()

    runner = app.test_cli_runner()
    result = runner.invoke(args=["experiment-report"])
    assert result.exit_code == 0
    assert "Version A: players=1, matches_finished=1, avg_matches_per_signin=0.50" in result.output
    assert "Version B: players=1, matches_finished=0, avg_matches_per_signin=0.00" in result.output
    assert "exp_alpha" not in result.output
    assert "exp_beta" not in result.output


def test_dashboard_explains_how_climbing_works(client):
    """Peer review issue #5: new players need to know how stars and ranks work."""
    from app.game.progression import RANKS

    sign_up(client, username="climb_help", password="password123")
    res = client.get("/dashboard")
    assert res.status_code == 200
    html = res.text
    assert 'id="how-climbing-works"' in html
    # Open by default for a brand-new player with no matches yet
    assert 'id="how-climbing-works" open' in html
    assert "+1 star" in html and "bonus star" in html
    # Every rank and its star target comes from the game rules, not hard-coded text
    for name, need in RANKS:
        assert name in html
        if need:
            assert f"{name} ({need} stars)" in html
