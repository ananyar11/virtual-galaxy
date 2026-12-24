"""Admin-tunable settings stored in the DB (override config.py defaults without a restart)."""
from sqlalchemy.orm import Session

from .config import settings
from .models import Setting

_DEFAULTS = {
    "retention_days": settings.retention_days,
    "blur_people_in_evidence": settings.blur_people_in_evidence,
    "confirm_frames": settings.confirm_frames,
    "min_confidence": settings.min_confidence,
}


def _cast(key: str, raw: str):
    d = _DEFAULTS[key]
    if isinstance(d, bool):
        return raw == "true"
    return type(d)(raw)


def get_runtime(db: Session) -> dict:
    out = dict(_DEFAULTS)
    for row in db.query(Setting).filter(Setting.key.in_(_DEFAULTS)).all():
        out[row.key] = _cast(row.key, row.value)
    return out


def set_runtime(db: Session, updates: dict) -> dict:
    for k, v in updates.items():
        if k not in _DEFAULTS or v is None:
            continue
        raw = ("true" if v else "false") if isinstance(v, bool) else str(v)
        row = db.get(Setting, k)
        if row:
            row.value = raw
        else:
            db.add(Setting(key=k, value=raw))
    db.commit()
    return get_runtime(db)
