"""Metrics and logs: the parts of the app built for the person on call.

Metrics: Prometheus scrapes GET /metrics.
  hisaab_http_requests_total{method,route,status}
  hisaab_http_request_duration_seconds{method,route}   (histogram, for p95 latency)
  hisaab_groups_created_total, hisaab_expenses_created_total,
  hisaab_settlements_created_total, hisaab_feedback_received_total
  hisaab_app_info{version,commit}                       (always 1, tells you what is deployed)

Why route="/api/groups/{group_id}" and not the real URL? Every group has its own
URL. Labelling by real URL would create a new time series per group and blow up
Prometheus memory. This is called a cardinality explosion.

Logs: one JSON object per line on stdout, so Loki can parse fields.
Every response carries X-Request-ID; the same id is in the log line.
"""

import json
import logging
import sys
import time
import uuid
from datetime import datetime, timezone

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

REQUESTS = Counter(
    "hisaab_http_requests_total",
    "HTTP requests handled",
    ["method", "route", "status"],
)
LATENCY = Histogram(
    "hisaab_http_request_duration_seconds",
    "HTTP request latency",
    ["method", "route"],
    buckets=(0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10),
)
GROUPS_CREATED = Counter("hisaab_groups_created_total", "Groups created")
EXPENSES_CREATED = Counter("hisaab_expenses_created_total", "Expenses added")
SETTLEMENTS_CREATED = Counter("hisaab_settlements_created_total", "Settlements recorded")
FEEDBACK_RECEIVED = Counter("hisaab_feedback_received_total", "Feedback messages received")
APP_INFO = Gauge("hisaab_app_info", "Deployed version", ["version", "commit"])

# Paths we do not want to count as user traffic (probes and scrapes).
_QUIET_PATHS = {"/healthz", "/readyz", "/metrics"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, tz=timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "fields", None)
        if extra:
            entry.update(extra)
        if record.exc_info:
            entry["exc"] = self.formatException(record.exc_info)
        return json.dumps(entry, default=str)


def setup_logging(level: str) -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # uvicorn's own access log would duplicate ours; we log requests below.
    logging.getLogger("uvicorn.access").disabled = True


log = logging.getLogger("hisaab.http")


def _route_template(request: Request) -> str:
    route = request.scope.get("route")
    path = getattr(route, "path", None)
    if path:
        return path
    # Unknown URLs (404s, static files) share one label to keep cardinality low.
    return "static" if not request.url.path.startswith("/api") else "unmatched"


class RequestMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
        request.state.request_id = request_id
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            response.headers["X-Request-ID"] = request_id
            return response
        finally:
            elapsed = time.perf_counter() - start
            path = request.url.path
            if path not in _QUIET_PATHS:
                route = _route_template(request)
                REQUESTS.labels(request.method, route, str(status)).inc()
                LATENCY.labels(request.method, route).observe(elapsed)
                level = logging.ERROR if status >= 500 else logging.INFO
                log.log(
                    level,
                    "request",
                    extra={
                        "fields": {
                            "request_id": request_id,
                            "method": request.method,
                            "route": route,
                            "path": path,
                            "status": status,
                            "duration_ms": round(elapsed * 1000, 1),
                        }
                    },
                )
