# Ticket P1-2: containerise the API. YOU write this file.
# Requirements and acceptance criteria are in the plan doc (Phase 1).
#
# Build:  docker build -t hisaab-api:dev app/api
# Run:    docker run --rm -p 8000:8000 -e DB_AUTO_CREATE=true -e DATABASE_URL=sqlite:////tmp/dev.db hisaab-api:dev
# Check:  curl localhost:8000/healthz
#
# Replace every TODO with real instructions. Delete the hint comments when you're done,
# but write the answers to the "Why?" questions in docs/worklog.md first.

# ---- Stage 1: build (has pip, compilers, caches: everything we DON'T want in production) ----
# TODO: FROM a slim official Python 3.13 image, and name this stage "build".
#       Why slim and not alpine for a Python app with compiled packages?

# TODO: copy ONLY requirements.txt first, then install it into a virtualenv at /venv.
#       Why copy requirements.txt before the code? (hint: layer caching)

# ---- Stage 2: runtime (small, no build tools) ----
# TODO: FROM the same slim image again.

# TODO: set PATH so /venv/bin comes first, and PYTHONUNBUFFERED=1.
#       Why does PYTHONUNBUFFERED matter for logs in Kubernetes?

# TODO: create a non-root user with a fixed UID (e.g. 10001).
#       Why a fixed number instead of just a name?

# TODO: copy /venv from the build stage, then copy alembic.ini, alembic/ and hisaab/.
#       Do NOT copy tests/ (write a .dockerignore next to this file).

# TODO: accept build args APP_VERSION and GIT_SHA and expose them as environment variables.
#       Jenkins will pass these in Phase 5 so /api/version tells you what is deployed.

# TODO: switch to the non-root user.

# TODO: document port 8000 and start: uvicorn hisaab.main:app --host 0.0.0.0 --port 8000 --no-access-log
#       Use the exec (JSON array) form. Why does the form matter for Ctrl+C and Kubernetes shutdowns?
