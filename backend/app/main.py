import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import inspect, text
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import Base, SessionLocal, engine
from .events import broadcaster
from .models import Camera
from .routers import auth, cameras, incidents
from .runtime import get_runtime
from .seed import seed
from .vision.pipeline import manager

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("campusguard")


def _add_missing_columns():
    """Tiny forward-only migration: add columns introduced after a database was first created."""
    insp = inspect(engine)
    for table in Base.metadata.sorted_tables:
        if not insp.has_table(table.name):
            continue
        existing = {c["name"] for c in insp.get_columns(table.name)}
        for col in table.columns:
            if col.name not in existing:
                ddl = f'ALTER TABLE {table.name} ADD COLUMN {col.name} {col.type.compile(engine.dialect)}'
                with engine.begin() as conn:
                    conn.execute(text(ddl))
                    if col.default is not None and col.default.is_scalar:  # back-fill existing rows
                        conn.execute(table.update().values({col.name: col.default.arg}))
                log.info("migrated: %s", ddl)


async def _retention_loop():
    while True:
        try:
            with SessionLocal() as db:
                days = get_runtime(db)["retention_days"]
            n = await asyncio.to_thread(incidents.purge_expired, days)
            if n:
                log.info("retention purge removed %s incidents", n)
        except Exception:
            log.exception("retention purge failed")
        await asyncio.sleep(6 * 3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(engine)
    _add_missing_columns()
    seed()
    broadcaster.loop = asyncio.get_running_loop()
    with SessionLocal() as db:  # resume cameras that were running before a restart
        for cam in db.query(Camera).filter(Camera.enabled.is_(True), Camera.status.in_(["running", "offline"])).all():
            manager.start(cam.id)
    task = asyncio.create_task(_retention_loop())
    yield
    task.cancel()
    manager.stop_all()


app = FastAPI(title="CampusGuard AI", version="1.0.0", lifespan=lifespan,
              description="AI-assisted campus CCTV monitoring: restricted-zone intrusion, after-hours presence, "
                          "loitering, crowding and camera tamper detection with human-in-the-loop review.")
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins.split(","), allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(auth.router)
app.include_router(cameras.router)
app.include_router(incidents.router)


@app.get("/api/health")
def health():
    return {"ok": True, "cameras_running": len([w for w in manager.workers.values() if w.is_alive()])}
