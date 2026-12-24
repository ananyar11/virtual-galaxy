import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth / users ----------
class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: "UserOut"


class UserOut(ORM):
    id: int
    username: str
    full_name: str
    role: str
    active: bool


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    full_name: str = ""
    password: str = Field(min_length=8)
    role: str = Field(pattern="^(admin|operator|viewer)$")


class UserUpdate(BaseModel):
    role: str | None = Field(default=None, pattern="^(admin|operator|viewer)$")
    active: bool | None = None
    password: str | None = Field(default=None, min_length=8)


# ---------- cameras ----------
class CameraBase(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    location: str = ""
    process_fps: float = Field(default=5.0, ge=0.5, le=30)
    loop_video: bool = True
    simulate_time: str | None = None
    enabled: bool = True

    @field_validator("simulate_time")
    @classmethod
    def _hhmm(cls, v):
        if v in (None, ""):
            return None
        if not _HHMM.match(v):
            raise ValueError("simulate_time must be HH:MM")
        return v


class CameraCreate(CameraBase):
    source_type: str = Field(pattern="^(file|rtsp|webcam)$")
    source: str = Field(min_length=1)


class CameraUpdate(BaseModel):
    name: str | None = None
    location: str | None = None
    process_fps: float | None = Field(default=None, ge=0.5, le=30)
    loop_video: bool | None = None
    simulate_time: str | None = None
    enabled: bool | None = None


class CameraOut(ORM, CameraBase):
    id: int
    source_type: str
    source: str
    status: str
    last_heartbeat: datetime | None
    zone_count: int = 0
    stats: dict = {}


# ---------- zones ----------
class ScheduleWindow(BaseModel):
    days: list[int] = Field(default_factory=lambda: [0, 1, 2, 3, 4, 5])
    start: str = "08:00"
    end: str = "18:00"

    @field_validator("start", "end")
    @classmethod
    def _hhmm(cls, v):
        if not _HHMM.match(v):
            raise ValueError("time must be HH:MM")
        return v

    @field_validator("days")
    @classmethod
    def _days(cls, v):
        if any(d < 0 or d > 6 for d in v):
            raise ValueError("days are 0 (Mon) .. 6 (Sun)")
        return v


class ZoneBase(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    polygon: list[list[float]] = Field(min_length=3)
    restricted: bool = False
    schedule: list[ScheduleWindow] = []
    loiter_seconds: int | None = Field(default=None, ge=5, le=3600)
    crowd_limit: int | None = Field(default=None, ge=1, le=500)
    sensitivity: str = Field(default="medium", pattern="^(low|medium|high)$")
    vehicles_prohibited: bool = False
    unattended_seconds: int | None = Field(default=None, ge=10, le=3600)
    running_limit: float | None = Field(default=None, ge=0.5, le=10)
    active: bool = True

    @field_validator("polygon")
    @classmethod
    def _norm(cls, v):
        for p in v:
            if len(p) != 2 or not all(0.0 <= c <= 1.0 for c in p):
                raise ValueError("polygon points must be normalised [x, y] in 0..1")
        return v


class ZoneCreate(ZoneBase):
    pass


class ZoneOut(ORM, ZoneBase):
    id: int
    camera_id: int


# ---------- incidents ----------
class IncidentOut(ORM):
    id: int
    camera_id: int
    camera_name: str = ""
    zone_id: int | None
    zone_name: str | None = None
    rule: str
    severity: str
    score: int
    title: str
    reasons: list[str]
    person_count: int
    occurrences: int
    confidence: float
    evidence: list[str]
    status: str
    review_note: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    acknowledged_at: datetime | None
    started_at: datetime
    last_seen_at: datetime


class IncidentReview(BaseModel):
    status: str = Field(pattern="^(acknowledged|confirmed|false_positive|resolved)$")
    note: str = ""


class SettingsOut(BaseModel):
    retention_days: int
    blur_people_in_evidence: bool
    confirm_frames: int
    min_confidence: float


class SettingsUpdate(BaseModel):
    retention_days: int | None = Field(default=None, ge=1, le=365)
    blur_people_in_evidence: bool | None = None
    confirm_frames: int | None = Field(default=None, ge=1, le=30)
    min_confidence: float | None = Field(default=None, ge=0.1, le=0.95)


TokenOut.model_rebuild()
