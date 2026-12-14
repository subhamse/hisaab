# Hisaab

Split trip and group expenses with friends. Free, no signup, no daily limit on expenses.

Hisaab is also a DevOps project run in public. It's a live service with real users, deployed and
operated end to end: containers, Terraform on AWS, Ansible, Kubernetes (k3s), Jenkins CI,
Argo CD (GitOps), Prometheus/Grafana/Loki monitoring, alerting, backups and incident postmortems.

> Live: _add your URL in Phase 4_ · Status page: _Phase 6_ · Dashboards: _Phase 6_

## Who owns what

| Folder | What's in it | Owner |
| --- | --- | --- |
| `app/api` | FastAPI backend, migrations, tests | Dev team |
| `app/frontend` | Static frontend + nginx config | Dev team |
| `app/*/Dockerfile`, `docker-compose.yml` | Containers | DevOps (you) |
| `infra/terraform` | AWS network, servers, S3, IAM, budget | DevOps |
| `ansible` | Server hardening, k3s, Jenkins | DevOps |
| `deploy/k8s` | Kubernetes manifests (Argo CD watches this) | DevOps |
| `jenkins`, `Jenkinsfile` | CI pipeline, Jenkins config as code | DevOps |
| `monitoring` | Dashboards, alert rules | DevOps |
| `scripts` | Smoke test and helpers | Shared |
| `docs` | Work log, runbooks, postmortems, evidence | DevOps |

## Run it on your laptop without Docker (to see what you're shipping)

```bash
cd app/api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q                                   # 16 tests should pass
alembic upgrade head                        # creates ./hisaab-dev.db (SQLite)
FRONTEND_DIR=../frontend uvicorn hisaab.main:app --reload
# open http://localhost:8000
```

## Endpoints the platform relies on

| Path | Used by | Meaning |
| --- | --- | --- |
| `/healthz` | Kubernetes liveness probe | Process is up (does not touch the DB) |
| `/readyz` | Kubernetes readiness probe | Can serve traffic (DB reachable) |
| `/metrics` | Prometheus | Request counts, latency histogram, business counters |
| `/api/version` | You, smoke test | Version and Git commit deployed |
| `/api/admin/feedback` | You | User feedback (needs `X-Admin-Token`) |
| `/api/chaos/slow`, `/api/chaos/error` | Alert drills | Off unless `CHAOS_ENABLED=true` |

## Configuration (environment variables)

| Variable | Default | Notes |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite:///./hisaab-dev.db` | `postgresql+psycopg://user:pass@host:5432/db` in real environments. Secret. |
| `ADMIN_TOKEN` | empty (admin off) | Secret. |
| `APP_VERSION`, `GIT_SHA` | `dev`, `unknown` | Set at image build time by Jenkins. |
| `LOG_LEVEL` | `INFO` | JSON logs on stdout. |
| `CHAOS_ENABLED` | `false` | Only for drills. |
| `DB_AUTO_CREATE` | `false` | Tests and quick local runs only. Production uses `alembic upgrade head`. |
