# Task: Review 3 — Integrated Build (Arena Climb)

Read `AGENTS.md` first; its rules apply. Build on `main` as merged in PR #2. Due **Wed Dec 2, 10 a.m.** — keep the scope to this list.

## Goal (from Canvas)
"Connect one user's action to a saved result they can find after signing in again." Account access, one useful action, **private history**, and a way to **update the display name and password**, with results stored on the server per account. Check a **wrong password**, a **second user's access**, an **expired session**, and a **repeated request to save the same result**, and record what happened. Choose how to present the app and explain the outcome of the AI/design experiment.

## Work on a branch
Issue "Review 3: integrated build", branch `review-3-integrated`, small commits, pull request that closes the issue.

## Build steps
1. **Dashboard** at `/dashboard` (private history): stars to the next rank first (star bar), then rank, wins, losses, current win streak, and the last 10 finished matches newest first, each linking to `/results/<id>`. Empty state for a new player ("No matches yet — play your first match"). After sign-in, land on the dashboard. Keep `/results` working (redirect to `/dashboard` is fine). Match `docs/mockups/` styling and the dashboard animation rules in `AGENTS.md`.
2. **Account page** at `/account` (Flask-WTF forms, CSRF on):
   - Display name: trimmed, 1–20 characters, not blank; shows on the dashboard and battle screen.
   - Password change: current password, new password (min 8 characters), confirm. Wrong current password → error, nothing changes. On success: re-hash, **increment `auth_version`**, keep the current browser signed in (update its session), so **every other session is signed out**.
3. **Expired sessions:** make the login session expire (`PERMANENT_SESSION_LIFETIME`, default 2 hours, configurable by env var; `session.permanent = True` at sign-in). An expired or revoked session redirects to sign-in with a clear message, and never shows private data.
4. **Repeated save requests (idempotency):** the battle screen sends the round number it is answering with each pick. If the server already recorded that round, it returns the stored result instead of adding a second round. Finishing a match updates stars/rank **exactly once**, even if the final pick is sent twice. Disable the fighter buttons while a pick is in flight.
5. **Safer redirect check:** replace the `next` check in `auth.py` with `urllib.parse.urlsplit`: allow only a value with no scheme, no host, starting with a single `/`, and no backslashes (blocks `/\evil.com`). Add a test for it.
6. **Nav:** Play · Dashboard · Account · Sign out (POST form).
7. **Experiment report:** add a CLI command `flask --app app experiment-report` that prints, for versions A and B, the number of players, matches finished, and average matches per sign-in. No personal data in the output. Add a "Result" section in `docs/experiment.md` that says what the data shows **only if Jefferson has run a playtest**; otherwise write "Playtest NOT RUN" and leave the table empty for him to fill in.

## Tests (predict expected results from the docs)
- **Integration:** dashboard shows only my matches and the empty state for a new user; display name valid/blank/too long; password change with wrong current password rejected; after a password change the old password fails, the new one works, and a second signed-in client is signed out; an expired session (set the lifetime to 1 second in the test config or freeze time) redirects to sign-in; sending the same round twice stores one round; sending the final pick twice changes stars once; second user gets 404 for my match and cannot see my dashboard data; `?next=/\evil.com` and `?next=https://x` stay on site.
- **Browser (Playwright, 375 px):** sign up → play a match → dashboard shows it → change display name → change password → sign out → old password fails → new password works → match still on the dashboard.
- Keep all existing tests passing; do not weaken assertions.

## Definition of done
- [ ] All tests pass locally and in GitHub Actions; link the green run.
- [ ] `docs/project-record.md` has a new top section with exactly this heading: `## Review 3 — Integrated Build`. Under it: links to the PR, the green run, the dashboard and account code, and a **Checks** table with one row each for wrong password, second user's access, expired session, repeated save request, and password change signing out other sessions — each with "what happened" from an actual run. Then Changed / Checked / Next. Unrun checks say NOT RUN.
- [ ] README "Run it" still correct; add the `experiment-report` command.
- [ ] Pull request opened; do not merge until Jefferson approves.

## Out of scope
Live hosting/deployment, analytics, Docker changes, anything in `docs/backlog.md`.
