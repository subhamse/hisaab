"""Hisaab API.

Run locally (no Docker):
    cd app/api
    pip install -r requirements.txt
    alembic upgrade head                 # creates tables in ./hisaab-dev.db
    FRONTEND_DIR=../frontend uvicorn hisaab.main:app --reload
    open http://localhost:8000

Production runs ONE uvicorn worker per container; scale with more replicas.
"""

import asyncio
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from . import observability as obs
from .config import Settings, load_settings
from .db import Base, make_engine, make_session_factory, ping
from .models import Expense, ExpenseShare, Feedback, Group, Member, Settlement
from .schemas import (
    ExpenseCreate,
    ExpenseOut,
    FeedbackCreate,
    FeedbackOut,
    GroupCreate,
    GroupOut,
    MemberCreate,
    MemberOut,
    MemberUpdate,
    SettlementCreate,
    SettlementOut,
    TransferOut,
)
from .settle import net_balances, rupees_to_paise, split_equally, suggest_transfers

log = logging.getLogger("hisaab")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    obs.setup_logging(settings.log_level)
    engine = make_engine(settings.database_url)
    SessionLocal = make_session_factory(engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if settings.db_auto_create:
            Base.metadata.create_all(engine)
        obs.APP_INFO.labels(settings.app_version, settings.git_sha).set(1)
        log.info(
            "starting",
            extra={"fields": {"version": settings.app_version, "commit": settings.git_sha}},
        )
        yield
        log.info("shutting down")
        engine.dispose()

    app = FastAPI(title="Hisaab", version=settings.app_version, lifespan=lifespan)
    app.state.settings = settings
    app.state.engine = engine
    app.add_middleware(obs.RequestMetricsMiddleware)

    def get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    # ---------- errors ----------

    @app.exception_handler(Exception)
    async def unhandled(request: Request, exc: Exception):
        log.exception(
            "unhandled error",
            extra={"fields": {"request_id": getattr(request.state, "request_id", None)}},
        )
        return JSONResponse(status_code=500, content={"detail": "Something went wrong on our side"})

    # ---------- probes and metrics (for Kubernetes and Prometheus) ----------

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        # Liveness: the process is up and can answer. Deliberately does NOT touch the DB:
        # if Postgres is down, restarting this container would not fix anything.
        return {"status": "ok"}

    @app.get("/readyz", include_in_schema=False)
    def readyz():
        # Readiness: can this pod serve real requests right now?
        try:
            ping(engine)
        except Exception as exc:  # noqa: BLE001
            log.warning("not ready", extra={"fields": {"error": str(exc)[:200]}})
            return JSONResponse(status_code=503, content={"status": "db unavailable"})
        return {"status": "ready"}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return PlainTextResponse(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/version")
    def version():
        return {"version": settings.app_version, "commit": settings.git_sha}

    # ---------- helpers ----------

    def load_group(db: Session, group_id: str) -> Group:
        group = db.get(Group, group_id)
        if group is None:
            raise HTTPException(status_code=404, detail="Group not found. Check the link.")
        return group

    def member_ids_of(group: Group) -> set[int]:
        return {m.id for m in group.members}

    def group_view(db: Session, group: Group) -> GroupOut:
        expenses = (
            db.execute(
                select(Expense)
                .where(Expense.group_id == group.id)
                .options(selectinload(Expense.shares))
                .order_by(Expense.created_at.desc(), Expense.id.desc())
            )
            .scalars()
            .all()
        )
        settlements = (
            db.execute(
                select(Settlement)
                .where(Settlement.group_id == group.id)
                .order_by(Settlement.created_at.desc(), Settlement.id.desc())
            )
            .scalars()
            .all()
        )
        ids = [m.id for m in group.members]
        net = net_balances(
            ids,
            [(e.paid_by, e.amount_paise, {s.member_id: s.share_paise for s in e.shares}) for e in expenses],
            [(s.from_member, s.to_member, s.amount_paise) for s in settlements],
        )
        return GroupOut(
            id=group.id,
            name=group.name,
            currency=group.currency,
            created_at=group.created_at,
            members=[MemberOut(id=m.id, name=m.name, upi_id=m.upi_id) for m in group.members],
            expenses=[
                ExpenseOut(
                    id=e.id,
                    description=e.description,
                    amount_paise=e.amount_paise,
                    paid_by=e.paid_by,
                    shares={s.member_id: s.share_paise for s in e.shares},
                    created_at=e.created_at,
                )
                for e in expenses
            ],
            settlements=[
                SettlementOut(
                    id=s.id,
                    from_member=s.from_member,
                    to_member=s.to_member,
                    amount_paise=s.amount_paise,
                    created_at=s.created_at,
                )
                for s in settlements
            ],
            balances=net,
            settle_up=[
                TransferOut(from_member=f, to_member=t, amount_paise=a)
                for f, t, a in suggest_transfers(net)
            ],
            total_spent_paise=sum(e.amount_paise for e in expenses),
        )

    # ---------- groups ----------

    @app.post("/api/groups", status_code=201, response_model=GroupOut)
    def create_group(body: GroupCreate, db: Session = Depends(get_db)):
        group = Group(name=body.name)
        group.members = [Member(name=n) for n in body.members]
        db.add(group)
        db.commit()
        obs.GROUPS_CREATED.inc()
        log.info("group created", extra={"fields": {"group_id": group.id, "members": len(body.members)}})
        return group_view(db, group)

    @app.get("/api/groups/{group_id}", response_model=GroupOut)
    def get_group(group_id: str, db: Session = Depends(get_db)):
        return group_view(db, load_group(db, group_id))

    # ---------- members ----------

    @app.post("/api/groups/{group_id}/members", status_code=201, response_model=MemberOut)
    def add_member(group_id: str, body: MemberCreate, db: Session = Depends(get_db)):
        group = load_group(db, group_id)
        if body.name.lower() in {m.name.lower() for m in group.members}:
            raise HTTPException(status_code=409, detail=f"{body.name} is already in this group")
        member = Member(group_id=group.id, name=body.name, upi_id=(body.upi_id or None))
        db.add(member)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail=f"{body.name} is already in this group")
        return MemberOut(id=member.id, name=member.name, upi_id=member.upi_id)

    @app.put("/api/groups/{group_id}/members/{member_id}", response_model=MemberOut)
    def update_member(group_id: str, member_id: int, body: MemberUpdate, db: Session = Depends(get_db)):
        group = load_group(db, group_id)
        member = next((m for m in group.members if m.id == member_id), None)
        if member is None:
            raise HTTPException(status_code=404, detail="Member not found")
        member.upi_id = (body.upi_id or "").strip() or None
        db.commit()
        return MemberOut(id=member.id, name=member.name, upi_id=member.upi_id)

    # ---------- expenses ----------

    @app.post("/api/groups/{group_id}/expenses", status_code=201, response_model=GroupOut)
    def add_expense(group_id: str, body: ExpenseCreate, db: Session = Depends(get_db)):
        group = load_group(db, group_id)
        valid = member_ids_of(group)
        if body.paid_by not in valid:
            raise HTTPException(status_code=422, detail="Payer is not in this group")
        if not set(body.split_between) <= valid:
            raise HTTPException(status_code=422, detail="Someone in the split is not in this group")
        amount = rupees_to_paise(body.amount)
        shares = split_equally(amount, body.split_between)
        expense = Expense(
            group_id=group.id, description=body.description, amount_paise=amount, paid_by=body.paid_by
        )
        expense.shares = [ExpenseShare(member_id=mid, share_paise=p) for mid, p in shares.items()]
        db.add(expense)
        db.commit()
        obs.EXPENSES_CREATED.inc()
        return group_view(db, group)

    @app.delete("/api/groups/{group_id}/expenses/{expense_id}", response_model=GroupOut)
    def delete_expense(group_id: str, expense_id: int, db: Session = Depends(get_db)):
        group = load_group(db, group_id)
        expense = db.get(Expense, expense_id)
        if expense is None or expense.group_id != group.id:
            raise HTTPException(status_code=404, detail="Expense not found")
        db.delete(expense)
        db.commit()
        return group_view(db, group)

    # ---------- settlements ----------

    @app.post("/api/groups/{group_id}/settlements", status_code=201, response_model=GroupOut)
    def add_settlement(group_id: str, body: SettlementCreate, db: Session = Depends(get_db)):
        group = load_group(db, group_id)
        valid = member_ids_of(group)
        if body.from_member not in valid or body.to_member not in valid:
            raise HTTPException(status_code=422, detail="Both people must be in this group")
        if body.from_member == body.to_member:
            raise HTTPException(status_code=422, detail="Someone cannot pay themselves")
        db.add(
            Settlement(
                group_id=group.id,
                from_member=body.from_member,
                to_member=body.to_member,
                amount_paise=rupees_to_paise(body.amount),
            )
        )
        db.commit()
        obs.SETTLEMENTS_CREATED.inc()
        return group_view(db, group)

    # ---------- feedback (your evidence that real users used it) ----------

    @app.post("/api/feedback", status_code=201)
    def feedback(body: FeedbackCreate, db: Session = Depends(get_db)):
        db.add(
            Feedback(
                group_id=body.group_id,
                rating=body.rating,
                message=body.message.strip(),
                page=body.page,
                app_version=settings.app_version,
            )
        )
        db.commit()
        obs.FEEDBACK_RECEIVED.inc()
        return {"status": "thanks"}

    def require_admin(x_admin_token: str | None = Header(default=None)):
        if not settings.admin_token or x_admin_token != settings.admin_token:
            raise HTTPException(status_code=401, detail="Admin token missing or wrong")

    @app.get("/api/admin/feedback", response_model=list[FeedbackOut], dependencies=[Depends(require_admin)])
    def list_feedback(db: Session = Depends(get_db)):
        rows = db.execute(select(Feedback).order_by(Feedback.created_at.desc()).limit(500)).scalars().all()
        return [
            FeedbackOut(
                id=f.id,
                group_id=f.group_id,
                rating=f.rating,
                message=f.message,
                page=f.page,
                app_version=f.app_version,
                created_at=f.created_at,
            )
            for f in rows
        ]

    # ---------- chaos (alert drills only; off unless CHAOS_ENABLED=true) ----------

    @app.get("/api/chaos/slow", include_in_schema=False)
    async def chaos_slow(ms: int = 2000):
        if not settings.chaos_enabled:
            raise HTTPException(status_code=404)
        await asyncio.sleep(min(max(ms, 0), 30000) / 1000)
        return {"slept_ms": ms}

    @app.get("/api/chaos/error", include_in_schema=False)
    def chaos_error():
        if not settings.chaos_enabled:
            raise HTTPException(status_code=404)
        raise RuntimeError("chaos: deliberate error for alert testing")

    # ---------- dev only: serve the frontend from this process ----------

    if settings.frontend_dir and Path(settings.frontend_dir).is_dir():
        app.mount("/", StaticFiles(directory=settings.frontend_dir, html=True), name="frontend")

    return app


app = create_app()
