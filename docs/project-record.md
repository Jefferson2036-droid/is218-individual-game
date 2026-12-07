# Project record

One entry per working session. Link the issue, the change (commit or PR) and the check.
Never write that a check passed unless it was run; write "NOT RUN — reason".

## Review 4 — Improve and Hand Off
- **Peer review issue:** [#5 Peer review – Account history and game features worked as expected](https://github.com/Jefferson2036-droid/is218-individual-game/issues/5) (opened by classmate Sarosh Aboobakker, 2026-12-06)
- **Change:** [PR #6 Explain stars and ranks on the dashboard](https://github.com/Jefferson2036-droid/is218-individual-game/pull/6)
- **Automated checks (CI):** [Tests run 47874871205](https://github.com/Jefferson2036-droid/is218-individual-game/actions/runs/47874871205), green on the PR
- **Setup steps for someone else:** [README → Run it](../README.md#run-it)

### What the reviewer did and what I changed
| | |
|---|---|
| Task given | Create an account, pick a fighter, finish a match, find the result again, change the display name; then sign out, make a second account and play again. No coaching. |
| What happened | Both accounts signed up, finished a match and saw their result saved in history. Account 2 saw only its own matches. The display-name change worked. No major problems. |
| Their suggestion | Add a short explanation of how the ranking and star system works, so new players know how to progress. |
| My decision | **Act.** Stars and ranks are the reason to keep playing (the whole point of the "almost there" experiment), so a player who doesn't understand them misses the main idea. |
| Change | A "How climbing works" panel on the dashboard: +1 star per win, a bonus star for every 3rd win in a row, −1 star per loss but never below the start of the rank, the rank ladder with star targets, and that the computer gets smarter at each rank. It opens automatically for new players. The rank names and star targets come from the game rules in `app/game/progression.py`, so the text can't drift from the code. |
| Check | New integration test `test_dashboard_explains_how_climbing_works`; full suite green in CI (run above). |
| Retry | NOT RUN yet — waiting for Sarosh to repeat the same task and comment on issue #5. |

### A/B experiment (what was actually observed)
- Sarosh's second account showed the "stars to next rank" message after its match (version B). He did not report which version his first account had.
- With one reviewer, this is a signal, not a result: I can't compare play-again behavior between A and B yet. Real playtest numbers from `flask --app app experiment-report`: NOT RUN with more players.

### Design pattern, AI help and how I checked it
- **Pattern:** each rank's computer opponent is a Strategy class (Random, Win-stay/Lose-shift, Predictor, Champion), compared against a single if/else function kept in `opponent_baseline.py`. The Strategy version is about twice as long but each behavior is tested on its own; the comparison is in [pattern-experiment.md](pattern-experiment.md#result).
- **AI help:** AI tools helped plan, draft the task briefs and write most of the code from those briefs. I made the design decisions, reviewed each pull request, played the game myself and only counted checks that actually ran (CI links above).

### Checked / not checked
- **Checked:** 63 automated tests (unit, Flask integration including two-user isolation, expired sessions, repeated saves, password change revoking other sessions, and a Playwright phone-size journey) run on every push and pull request.
- **Not checked yet:** the reviewer's retry; a multi-player A/B playtest; a hosted public URL (the game runs locally using the README steps).

**Changed:** Responded to the first real peer review with a dashboard explanation of stars and ranks, tested it, and documented the hand-off.
**Checked:** CI green on PR #6.
**Next:** Sarosh retries the task on issue #5; close the issue after his comment; host the game for the final demo if time allows.

## Review 3 — Integrated Build
- **PR:** [#4 Review 3: integrated build](https://github.com/Jefferson2036-droid/is218-individual-game/pull/4)
- **GitHub Actions green run:** [run 46526082705](https://github.com/Jefferson2036-droid/is218-individual-game/actions/runs/46526082705) (62 tests, branch `review-3-integrated`)
- **Dashboard code:** [`app/views/dashboard.py`](../app/views/dashboard.py), [`app/templates/dashboard.html`](../app/templates/dashboard.html)
- **Account code:** [`app/views/account.py`](../app/views/account.py), [`app/templates/account.html`](../app/templates/account.html), [`app/forms.py`](../app/forms.py)

### Checks
| Check | What happened (observed run) |
|---|---|
| Wrong password | `test_wrong_password_is_rejected` (sign-in) and `test_password_change_validation_and_revokes_other_sessions` (account password change) ran in `pytest`: wrong sign-in password returned HTTP 200 with `"Invalid username or password."`; wrong current password on `/account` returned `"That isn't your current password."`, left `auth_version` unchanged, and kept the second client signed in. |
| Second user's access | `test_two_user_isolation_another_user_cannot_open_my_match` and `test_dashboard_empty_state_recent_10_and_isolation` ran in `pytest`: User 2 received HTTP 404 on User 1's `/play/<id>/pick` and `/results/<id>`, saw only the empty state on `/dashboard`, and saw zero of User 1's match links. |
| Expired session | `test_expired_session_redirects_to_sign_in` ran in `pytest` with `PERMANENT_SESSION_LIFETIME=timedelta(seconds=1)`: after sleeping 2.2 s, `GET /dashboard` returned HTTP 302 to `/sign-in?next=%2Fdashboard`, showed `"Please sign in to continue..."`, and rendered no private user data. |
| Repeated save request | `test_repeated_round_and_final_pick_are_idempotent` and `test_concurrent_duplicate_round_integrity_error_returns_stored_round` ran in `pytest`: re-sending round 1 or the final round 3 returned HTTP 200 with the stored round and incremented stars (`+1`) only once; a concurrent insert triggering SQLite `IntegrityError` on `uq_round_match_n` rolled back cleanly and returned HTTP 200 with the stored round. |
| Password change signing out other sessions | `test_password_change_validation_and_revokes_other_sessions` ran in `pytest` with two test clients (`c1`, `c2`): after `c1` changed password, `c1` stayed signed in (`GET /dashboard` → 200), `c2` was redirected to `/sign-in` (`302`), the old password failed, and the new password succeeded. |

**Changed:** Implemented the Review 3 integrated build on branch `review-3-integrated` (AI-assisted with Antigravity):
- **Dashboard (`/dashboard`):** Added [`app/views/dashboard.py`](../app/views/dashboard.py) and [`app/templates/dashboard.html`](../app/templates/dashboard.html) showing stars to the next rank first, rank/wins/losses/win streak, the last 10 finished matches newest first (linking to `/results/<id>`), and the `"No matches yet — play your first match"` empty state. Sign-in now lands on `/dashboard`; `/results` remains working.
- **Account maintenance (`/account`):** Added [`app/views/account.py`](../app/views/account.py), [`app/templates/account.html`](../app/templates/account.html), and `DisplayNameForm` / `ChangePasswordForm` in [`app/forms.py`](../app/forms.py) for trimmed 1–20 char display names and password changes (min 8 chars, increments `auth_version`, keeps current session active, invalidates other sessions).
- **Expiring sessions:** Configured `PERMANENT_SESSION_LIFETIME` (default 2 hours via `SESSION_LIFETIME_SECONDS`) in [`app/__init__.py`](../app/__init__.py), set `session.permanent = True` at sign-in/sign-up, added `expires_at` on `LoginSession` in [`app/models.py`](../app/models.py), and cleared stale/revoked sessions in `load_user`.
- **Idempotent pick saves & concurrency guard:** Added `uq_round_match_n` unique constraint on `Round`, sent `round` with each pick from [`app/templates/battle.html`](../app/templates/battle.html), returned stored round/match results on repeated picks in [`app/views/play.py`](../app/views/play.py), and caught `IntegrityError` with rollback + stored-round return on concurrent writes.
- **Safer redirect & shared nav:** Replaced the `next` check in [`app/views/auth.py`](../app/views/auth.py) with `urllib.parse.urlsplit` (blocking schemes, hosts, `//`, and backslashes such as `/\evil.com`), and unified the `Play · Dashboard · Account · Sign out` nav in [`app/templates/_nav.html`](../app/templates/_nav.html).
- **Experiment report & docs:** Added `flask --app app experiment-report` CLI command in [`app/__init__.py`](../app/__init__.py), added `## Result` (`Playtest NOT RUN`) to [`docs/experiment.md`](../docs/experiment.md), updated [`README.md`](../README.md) with `experiment-report` and the one-time local `arena.db` deletion note, and added `review-3-integrated` to [`.github/workflows/tests.yml`](../.github/workflows/tests.yml).

**Checked:**
- Full test suite passed locally after code, test, and config changes: `.venv/bin/pytest -v` — **62 passed**, 1 warning (`PytestRemovedIn10Warning` from `pytest-playwright`) in 12.35s:
  - 12 unit tests in `tests/test_rules.py` — PASSED
  - 8 unit tests in `tests/test_progression.py` — PASSED
  - 15 unit tests in `tests/test_opponent.py` — PASSED
  - 6 unit tests in `tests/test_match.py` — PASSED
  - 20 integration tests in `tests/test_flask_integration.py` (including dashboard, account display name & password change, session revocation, session expiry, idempotency, concurrent `IntegrityError` handling, `?\next=/\evil.com`, and `experiment-report` CLI) — PASSED
  - 1 Playwright browser test in `tests/test_browser.py` (375 px mobile viewport: sign up → keyboard match → dashboard → rename → password change → sign out → old password fails → new password works → match still on dashboard) — PASSED
- GitHub Actions CI run — PASSED: [run 46526082705](https://github.com/Jefferson2036-droid/is218-individual-game/actions/runs/46526082705).
- Classmate playtest — NOT RUN.

**Next:** Merge the PR; run the A/B playtest with real players and record `experiment-report` output in docs/experiment.md; partner review issue on the research site; live hosting for Review 4.

## 2026-11-23 — Review 2: Review Findings Fixed (Open Redirect, POST Sign-out, CSRF Test)
**Changed:** Addressed three review findings on branch `review-2-slice` (AI-assisted with Antigravity):
- Open redirect defense in `app/views/auth.py`: validated `next` parameter to only follow relative paths inside the application (starts with `/` and not `//`); otherwise redirects to `/play`.
- Secure sign-out: converted `/sign-out` to POST-only with a CSRF-protected form button across the nav bars (`app/templates/battle.html`, `app/templates/results.html`, `app/templates/result_detail.html`). Updated `tests/helpers.py` to use POST.
- Tests updated & added:
  - Added integration test `test_next_parameter_ignores_offsite_urls` verifying `?next=https://example.com` and `?next=//evil.com` redirect internally to `/play`.
  - Added integration test `test_sign_out_is_post_only` verifying GET yields 405 while POST succeeds.
  - Added integration test `test_pick_without_csrf_token_header_is_rejected_when_csrf_enabled` verifying picks without `X-CSRFToken` are rejected with HTTP 400 when CSRF is enabled, and succeed with the token.
  - In `tests/test_browser.py`, updated the assertion to specifically verify the saved match's actual score (`3 – 0`) appears on `/results`.
**Checked:**
- Full test suite passed locally: `pytest` — 54 passed, 1 warning (deprecation notice about pytest fixture inheritance) in 8.20s:
  - 12 unit tests in `tests/test_rules.py` — PASSED
  - 8 unit tests in `tests/test_progression.py` — PASSED
  - 15 unit tests in `tests/test_opponent.py` — PASSED
  - 6 unit tests in `tests/test_match.py` — PASSED
  - 12 integration tests in `tests/test_flask_integration.py` — PASSED
  - 1 Playwright browser journey test in `tests/test_browser.py` — PASSED
- GitHub Actions CI workflow passed green on push and PR: [Run #45271938637](https://github.com/Jefferson2036-droid/is218-individual-game/actions/runs/45271938637) — PASSED.
- Playtest with classmates — NOT RUN.
- Partner review — NOT RUN.
**Next:** Review 3 slice (dashboard, account maintenance with display name and password change session revocation).

## 2026-11-23 — Review 2: First Working Slice (Flask rebuild & Strategy pattern)
**Changed:** Built the first working slice for Review 2 on branch `review-2-slice` (AI-assisted with Antigravity), tracked in Issue [#1](https://github.com/Jefferson2036-droid/is218-individual-game/issues/1) and Pull Request [#2](https://github.com/Jefferson2036-droid/is218-individual-game/pull/2):
- Replaced the legacy FastAPI layer with Flask (`app/__init__.py`, `app/models.py`, `app/forms.py`, `app/views/auth.py`, `app/views/play.py`, `app/views/results.py`).
- Removed coins and items (`app/game/items.py` removed; coin fields purged from `app/game/progression.py`). Preserved ranks, stars, floor rule, and win streaks.
- Implemented the Strategy pattern in `app/game/opponent.py` (`RandomStrategy`, `WinStayLoseShiftStrategy`, `PredictorStrategy`, `ChampionStrategy`) with a rank factory. Preserved procedural baseline in `app/game/opponent_baseline.py` and documented findings in `docs/pattern-experiment.md`.
- Implemented accounts (sign up, sign in, sign out) with Flask-Login, Werkzeug password hashing, and Flask-WTF CSRF protection. Randomly assigned experiment version A or B per account.
- Implemented server-authoritative best-of-5 match engine (`POST /play/start`, `POST /play/<match_id>/pick`) storing every round in `rounds` and saving finished matches in `matches`.
- Implemented saved results (`GET /results`, `GET /results/<match_id>`) for reopening finished matches.
- Created retro pixel courtyard UI matching mockups with snappy 2s round animations, keyboard navigation (1/2/3, Enter), and result modal (version B nudge vs version A control).
- Added `.github/workflows/tests.yml` for automated CI on push and pull requests.
- Updated `README.md` with Flask execution commands.
**Checked:**
- Full test suite passed locally: `pytest` — 51 passed, 1 warning (deprecation notice about pytest fixture inheritance) in 7.97s:
  - 12 unit tests in `tests/test_rules.py` (all 9 matchups, counters, validation) — PASSED
  - 8 unit tests in `tests/test_progression.py` (stars, streak bonus, rank floor, promotion) — PASSED
  - 15 unit tests in `tests/test_opponent.py` (all strategies, factory mapping, bounds clamping) — PASSED
  - 6 unit tests in `tests/test_match.py` (best-of-5 match rules, simulation) — PASSED
  - 9 integration tests in `tests/test_flask_integration.py` (auth, duplicate username rejection, wrong password rejection, full match saved, abandoned match exclusion, server-authority over client results, cross-user 404 isolation, session persistence) — PASSED
  - 1 Playwright browser journey test in `tests/test_browser.py` (sign up, play match with keyboard 1/2/3, result modal, view /results, sign out on 375px mobile viewport) — PASSED
- GitHub Actions CI workflow passed green on push and PR: [Run #45270339913](https://github.com/Jefferson2036-droid/is218-individual-game/actions/runs/45270339913) — PASSED.
- Playtest with classmates — NOT RUN.
- Partner review — NOT RUN.
**Next:** Review 3 slice (dashboard, account maintenance with display name and password change session revocation).

## 2026-11-23 — Plan re-done, scope narrowed, stack changed to Flask
**Changed:** Re-did the Plan one decision at a time. Kept Arena Climb but cut coins, gear and the armory to a new backlog. Compared two audiences (A: 2048-style quick competitor, B1: Wordle-style daily player) and chose A. Wrote Dream / Working Promise; chose the "almost there" A/B nudge as the creative experiment and Strategy vs if/else as the pattern experiment. Changed the stack to Flask + Flask-Login because the first build's hand-made scrypt/JWT auth did not meet the "supported authentication component" rule. Rewrote the five stories (a saved result is one match; dashboard shows wins and losses only), flow and architecture (in-progress match in the database, rounds table). Planned keyboard, phone and privacy checks; chose GoatCounter and matches-per-session. Options laid out with Claude; I made each choice.
**Checked:** Plan docs only; no code changed. Partner review — NOT RUN. Playtest — NOT RUN. GoatCounter and Plausible pricing — NOT CHECKED on their sites.
Front end planned (server-rendered pages, retro pixel castle-courtyard look, quick rounds, result pop-up, random A/B per account) and five phone screens mocked up as static HTML in docs/mockups/. Added AGENTS.md for the Flask rebuild with a coding agent.
**Next:** Publish the research site; partner review in class Nov 25 with the A/B playtest; rebuild on Flask.

## 2026-11-13 — Repository scaffold
**Changed:** Created the repo structure and Plan templates (README, docs/, research/, PR and issue templates).
**Checked:** Markdown links between files — NOT RUN. No automated checks exist yet.
**Next:** Fill in the two-concept comparison, choose the audience, confirm the stack against Canvas, write the experiment.

## 2026-11-16 — Pages: the game is playable in the browser
**Changed:** Added the game's pages (`app/static/`): sign in and register, the battle screen now driven by the API, dashboard, armory and account settings. The API serves them at `/`. Docker image now includes the pages and the fighter images; added `.dockerignore`. The Friday prototype in `prototype/` is unchanged and kept for reference. Written with Claude.
**Checked:** Before this change, on my Mac: Docker Compose started the API and PostgreSQL, and a browser check against it registered an account, played and saved a match, and confirmed log-out (dashboard and armory endpoints were not in that build yet). For the pages: a headless-Chrome run of the whole flow (bad login, register, win three matches, rank up, equip unlocked gear, lose a match, dashboard, buy and equip in the armory, rename, change password, log out, old password refused, new password accepted, reload keeps the session) passed with no script errors — but against a stand-in server built on the real `app/game` code, not the real API. Display name `<b>Jeff</b>` shows as text. 47 pure-logic tests pass in Claude's workspace. Full `pytest` on my Mac (expected 86) and the pages against the real API in Docker — NOT RUN yet.
**Next:** `pytest`, rebuild Docker, play at http://localhost:8000; then a Playwright test in the repo, GitHub Actions, restyle the battle screen as my own design.

## 2026-11-16 — Back end: dashboard, account update, armory
**Changed:** Added API endpoints for the dashboard (progress, stats, last 10 matches, gear), account update (display name, password) and armory (buy with coins, equip, unequip). With the earlier work, all five flow steps now exist in the API; none has a web page yet. Written with Claude.
**Checked:** 47 pure-logic tests still pass in Claude's workspace. The 17 new API tests (`tests/test_api_dashboard.py`) and the reorganized earlier API tests — NOT RUN yet on a machine with FastAPI installed. Expected total: 84.
**Next:** Run `pytest` on my Mac; then build the pages (login, battle screen wired to the API, dashboard, armory) and a Playwright test of the whole flow.

## 2026-11-16 — Back end: accounts, match logic, saved results
**Changed:** Started the build. Added `app/` (FastAPI): game rules, computer opponent, match and progression as plain Python in `app/game/`; accounts (register, log in, log out, /api/me); match API where the server decides every round and saves the result, stars, coins, rank-ups and unlocks when a match ends. Added Dockerfile, docker-compose.yml (API + PostgreSQL), requirements and tests. Architecture and stack docs updated to match what was built. Written with Claude.
**Checked:** `pytest`: 47 tests passed for rules, opponent, match, progression, password hashing and tokens (run in Claude's workspace, Python 3.13). Then on my Mac (Python 3.12, fresh `.venv`): `pytest` — 67 passed, 1 warning (a Starlette deprecation notice about the httpx test client; no failures), including all 20 API test cases. `docker compose up --build` — NOT RUN yet (Docker Desktop was not running).
**Next:** Start Docker Desktop and run `docker compose up --build`; then dashboard, account update and armory; then connect the battle screen.

## 2026-11-13 — Retro battle-screen look
**Changed:** Restyled the prototype as a retro handheld battle screen (my request): fighters on platforms, HP bars for rounds, typewriter text box, four-option command menu, pixelated Blender sprites, simple attack/hit/knockout animations. Game rules unchanged. Kept our own art and names; no material from other games. Built with Claude.
**Checked:** Headless Chrome: no script errors; full matches played through the text flow; rank-up unlock screen with the Gold Armor sprite; equipped gear shows in battle; 500 simulated matches across all ranks; desktop and phone layouts checked from screenshots. Playtest with classmates — NOT RUN.
**Next:** Playtest; refine gear tint so faces and hair keep their colors.

## 2026-11-13 — First Blender renders
**Changed:** Ran art/blender/make_sprites.py in Blender 5.3 (from Blender's Python console, run by Claude). It produced 9 sprites in art/renders: Knight, Archer and Wizard, each in starter look plus two gear variants.
**Checked:** All 9 PNGs are 512×512 with transparent backgrounds; reviewed on a contact sheet: textured, idle pose, fully in frame, gear tints visible. Prototype loads the images (emoji fallback when they are missing).
**Known issue:** The gear tint colors the whole model, including faces and hair. Next pass: tint only armor/cloth materials or texture regions.
**Next:** Playtest with classmates; refine gear look.

## 2026-11-13 — Models added, Blender render attempted
**Changed:** Downloaded Quaternius "LowPoly RPG Characters" (CC0) and added Warrior (as Knight), Ranger (as Archer) and Wizard as FBX with textures to art/models, with license and source table. Updated make_sprites.py: attaches textures by material name, uses the Idle pose, 3/4 camera angle, can run inside Blender's window. Prototype now shows art/renders images when they exist and falls back to emoji. Done with Claude.
**Checked:** Prototype in headless Chrome: no script errors, emoji fallback works when renders are missing. Render run in Blender 5.3 — NOT RUN to completion (screen became unavailable mid-attempt).
**Next:** Run the render command in Terminal; review the images; push.

## 2026-11-13 — Art decision: Blender
**Changed:** Decided to use Blender for the fighters' art, with free CC0 Quaternius models and a Python script (`art/blender/make_sprites.py`) that renders every fighter + gear variant as a PNG. 2D sprites first; real-time 3D with Three.js is a stretch goal. Added docs/art-pipeline.md, art/models/README.md, stack and source updates. Pros/cons discussed and script written with Claude.
**Checked:** Script passes a Python syntax check. Rendering in Blender — NOT RUN (Blender not installed, models not downloaded).
**Next:** Install Blender; download the Quaternius knight and RPG character packs into art/models; run the script and fix camera framing; record model sources in art/models/README.md.

## 2026-11-13 — Playtest prototype
**Changed:** Added `prototype/index.html`, a single-page clickable prototype for the creative experiment (fighters, best-of-5 matches, four ranks with a smarter computer at each, coins, unlocks, armory, playtest counter). Built with Claude.
**Checked:** Opened in headless Chrome: no console errors; rule logic checked (Wizard beats Knight, Knight beats Archer, Archer beats Wizard); win-stay/lose-shift and habit predictions checked on sample inputs; 800 simulated matches across all four ranks ran without errors; rank-up, equip, buy and mobile layout checked from screenshots. Playtest with classmates — NOT RUN.
**Next:** Playtest with 3–5 classmates and record results in experiment.md.

## 2026-11-13 — Concept decided: Arena Climb (Knight, Archer, Wizard)
**Changed:** Replaced the Pattern Reader draft with my own direction: rock paper scissors needs a reason to keep playing, so the game is now a rank climb against a computer that gets harder as you win, with cosmetic gear unlocks. I chose the audience (college students), the difficulty approach (gets harder as you win) and the theme (Knight, Archer, Wizard). Rewrote concepts, audience, flow, user stories, architecture and experiment; added game-design.md; added 12 sources. Drafting and source search done with Claude.
**Checked:** Sources were found through web search; source 1 (NYT game) and source 5 (arXiv paper) not opened directly — NOT RUN. Experiment — NOT RUN. Stack not yet checked against Canvas — NOT RUN.
**Next:** Run the paper/clickable playtest with 3–5 classmates; check Canvas for a required stack; open one GitHub issue per Plan item and link them here.

## 2026-11-13 — Plan drafts for the rock paper scissors concept
**Changed:** Drafted the two-concept comparison (Five-Move Duel vs Pattern Reader), audience, flow, five user stories, stack table and experiment plan. Drafts were written with Claude and still need my review.
**Checked:** Repository published to GitHub and local `main` tracks `origin/main` (checked with `git status`). Links between docs — NOT RUN. Experiment — NOT RUN. No sources collected yet.
**Next:** Confirm the concept decision and audience; look at 2–3 existing rock paper scissors games and record them in research/sources.md; confirm the stack against Canvas; open one issue per Plan item and link them here.

<!-- Copy for each new session:
## YYYY-MM-DD — Title
**Changed:** what changed (#issue, commit/PR link)
**Checked:** which check, with link — or NOT RUN — reason
**Next:** next step (#issue)
-->
