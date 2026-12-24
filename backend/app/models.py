from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(128), default="")
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(16), default="viewer")  # admin | operator | viewer
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Camera(Base):
    __tablename__ = "cameras"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    location: Mapped[str] = mapped_column(String(128), default="")
    source_type: Mapped[str] = mapped_column(String(16), default="file")  # file | rtsp | webcam
    source: Mapped[str] = mapped_column(String(512))  # path, rtsp url or webcam index
    process_fps: Mapped[float] = mapped_column(Float, default=5.0)
    loop_video: Mapped[bool] = mapped_column(Boolean, default=True)
    # For recorded footage: pretend the clip starts at this local time ("22:30") so schedules can be demoed.
    simulate_time: Mapped[str | None] = mapped_column(String(5), nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(16), default="stopped")  # stopped | running | offline | error
    last_heartbeat: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    zones: Mapped[list["Zone"]] = relationship(back_populates="camera", cascade="all, delete-orphan")


class Zone(Base):
    """A polygon drawn on one camera view plus the policy that applies inside it."""

    __tablename__ = "zones"
    id: Mapped[int] = mapped_column(primary_key=True)
    camera_id: Mapped[int] = mapped_column(ForeignKey("cameras.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(128))
    # Normalised [[x, y], ...] in 0..1 so zones survive resolution changes.
    polygon: Mapped[list] = mapped_column(JSON)
    restricted: Mapped[bool] = mapped_column(Boolean, default=False)
    # Allowed-access windows: [{"days": [0..6], "start": "08:00", "end": "18:00"}]. Empty + restricted = never allowed.
    schedule: Mapped[list] = mapped_column(JSON, default=list)
    loiter_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    crowd_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    sensitivity: Mapped[str] = mapped_column(String(8), default="medium")  # low | medium | high
    vehicles_prohibited: Mapped[bool] = mapped_column(Boolean, default=False)
    unattended_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    running_limit: Mapped[float | None] = mapped_column(Float, nullable=True)  # body heights / second
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    camera: Mapped[Camera] = relationship(back_populates="zones")


class Incident(Base):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    camera_id: Mapped[int] = mapped_column(ForeignKey("cameras.id", ondelete="CASCADE"), index=True)
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zones.id", ondelete="SET NULL"), nullable=True)
    rule: Mapped[str] = mapped_column(String(32), index=True)  # see vision.rules.TITLES
    severity: Mapped[str] = mapped_column(String(16), index=True)  # low | medium | high | critical
    score: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(256))
    reasons: Mapped[list] = mapped_column(JSON, default=list)  # human readable "why was this flagged"
    track_ids: Mapped[list] = mapped_column(JSON, default=list)
    person_count: Mapped[int] = mapped_column(Integer, default=0)
    occurrences: Mapped[int] = mapped_column(Integer, default=1)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    evidence: Mapped[list] = mapped_column(JSON, default=list)  # relative jpg paths, oldest first
    status: Mapped[str] = mapped_column(String(16), default="new", index=True)  # new | acknowledged | confirmed | false_positive | resolved
    review_note: Mapped[str] = mapped_column(Text, default="")
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    camera: Mapped[Camera] = relationship()
    zone: Mapped[Zone | None] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    username: Mapped[str] = mapped_column(String(64), default="system")
    action: Mapped[str] = mapped_column(String(64), index=True)
    target: Mapped[str] = mapped_column(String(128), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(String(256))
