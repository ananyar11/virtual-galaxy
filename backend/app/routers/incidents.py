from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..events import broadcaster
from ..models import Camera, Incident, User, Zone, utcnow
from ..schemas import IncidentReview
from ..security import audit, current_user, current_user_query, require, user_from_token
from ..serializers import incident_dict

router = APIRouter(prefix="/api", tags=["incidents & analytics"])
OPEN = ("new", "acknowledged")


def _local(dt: datetime) -> datetime:
    """DB stores naive UTC; charts are read by people on campus, so bucket in server local time."""
    return dt.replace(tzinfo=timezone.utc).astimezone()


def _redact(d: dict, user: User) -> dict:
    """Viewers (e.g. management) see that something happened, never the footage."""
    if user.role == "viewer":
        d = {**d, "evidence": []}
    return d


@router.get("/incidents")
def list_incidents(status: str | None = None, rule: str | None = None, severity: str | None = None,
                   camera_id: int | None = None, days: int = 30, limit: int = 200,
                   db: Session = Depends(get_db), user: User = Depends(current_user)):
    q = db.query(Incident).filter(Incident.started_at >= utcnow() - timedelta(days=days))
    if status == "open":
        q = q.filter(Incident.status.in_(OPEN))
    elif status:
        q = q.filter(Incident.status == status)
    if rule:
        q = q.filter(Incident.rule == rule)
    if severity:
        q = q.filter(Incident.severity == severity)
    if camera_id:
        q = q.filter(Incident.camera_id == camera_id)
    rows = q.order_by(Incident.id.desc()).limit(min(limit, 1000)).all()
    return [_redact(incident_dict(i), user) for i in rows]


@router.get("/incidents/{incident_id}")
def get_incident(incident_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(404, "Incident not found")
    audit(db, user, "incident_viewed", f"incident {incident_id}")
    return _redact(incident_dict(inc), user)


@router.post("/incidents/{incident_id}/review")
def review_incident(incident_id: int, body: IncidentReview, db: Session = Depends(get_db),
                    user: User = Depends(require("admin", "operator"))):
    inc = db.get(Incident, incident_id)
    if not inc:
        raise HTTPException(404, "Incident not found")
    allowed = {"new": {"acknowledged", "confirmed", "false_positive", "resolved"},
               "acknowledged": {"confirmed", "false_positive", "resolved"},
               "confirmed": {"resolved"}, "false_positive": set(), "resolved": set()}
    if body.status not in allowed[inc.status]:
        raise HTTPException(409, f"Cannot move incident from {inc.status} to {body.status}")
    now = utcnow()
    if inc.acknowledged_at is None:
        inc.acknowledged_at = now
    inc.status = body.status
    if body.note:
        inc.review_note = (inc.review_note + "\n" if inc.review_note else "") + f"[{user.username}] {body.note}"
    inc.reviewed_by, inc.reviewed_at = user.id, now
    db.commit()
    audit(db, user, f"incident_{body.status}", f"incident {incident_id}", body.note)
    d = incident_dict(inc)
    broadcaster.publish("incident_updated", d)
    return d


@router.get("/evidence/{day}/{name}")
def evidence_file(day: str, name: str, db: Session = Depends(get_db),
                  user: User = Depends(current_user_query)):
    if user.role == "viewer":
        raise HTTPException(403, "Viewers cannot access footage")
    if not (day.isdigit() and name.endswith(".jpg") and "/" not in name and ".." not in name):
        raise HTTPException(400, "Bad path")
    path = settings.storage_dir / "evidence" / day / name
    if not path.is_file():
        raise HTTPException(404, "Evidence expired or missing")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/analytics/summary")
def summary(days: int = 7, db: Session = Depends(get_db), _: User = Depends(current_user)):
    since = utcnow() - timedelta(days=days)
    rows = db.query(Incident).filter(Incident.started_at >= since).all()
    cams = db.query(Camera).all()
    zones = {z.id: z.name for z in db.query(Zone).all()}

    by_rule, by_sev, by_status = Counter(), Counter(), Counter()
    by_hour = [0] * 24
    by_day: dict[str, int] = {}
    for d in range(days - 1, -1, -1):
        by_day[(datetime.now() - timedelta(days=d)).strftime("%Y-%m-%d")] = 0
    rule_fb = defaultdict(lambda: {"confirmed": 0, "false_positive": 0})
    zone_fb = defaultdict(lambda: {"confirmed": 0, "false_positive": 0, "total": 0})
    ack_secs = []
    for i in rows:
        by_rule[i.rule] += 1
        by_sev[i.severity] += 1
        by_status[i.status] += 1
        local = _local(i.started_at)
        by_hour[local.hour] += 1
        key = local.strftime("%Y-%m-%d")
        by_day[key] = by_day.get(key, 0) + 1
        if i.status in ("confirmed", "false_positive"):
            rule_fb[i.rule][i.status] += 1
        if i.zone_id:
            zone_fb[i.zone_id]["total"] += 1
            if i.status in ("confirmed", "false_positive"):
                zone_fb[i.zone_id][i.status] += 1
        if i.acknowledged_at:
            ack_secs.append((i.acknowledged_at - i.started_at).total_seconds())

    precision = {}
    for r, fb in rule_fb.items():
        n = fb["confirmed"] + fb["false_positive"]
        precision[r] = {"reviewed": n, "precision": round(fb["confirmed"] / n, 3) if n else None, **fb}
    reviewed = sum(v["reviewed"] for v in precision.values())
    overall = (sum(v["confirmed"] for v in precision.values()) / reviewed) if reviewed else None

    # Feedback loop: turn operator verdicts into concrete tuning advice
    suggestions = []
    for zid, fb in zone_fb.items():
        n = fb["confirmed"] + fb["false_positive"]
        if n >= 3 and fb["false_positive"] / n >= 0.5:
            suggestions.append(f"Zone '{zones.get(zid, zid)}': {fb['false_positive']}/{n} reviewed alerts were false "
                               f"positives - consider redrawing the polygon, raising the loiter time or lowering "
                               f"sensitivity.")
    stale = sum(1 for i in rows if i.status == "new" and (utcnow() - i.started_at).total_seconds() > 900)
    if stale:
        suggestions.append(f"{stale} alert(s) have waited more than 15 minutes without acknowledgement.")

    return {
        "days": days, "total": len(rows), "open": sum(by_status[s] for s in OPEN),
        "by_rule": by_rule, "by_severity": by_sev, "by_status": by_status, "by_hour": by_hour, "by_day": by_day,
        "precision": precision, "overall_precision": round(overall, 3) if overall is not None else None,
        "reviewed": reviewed,
        "mean_ack_seconds": round(sum(ack_secs) / len(ack_secs), 1) if ack_secs else None,
        "cameras": {"total": len(cams), "running": sum(c.status == "running" for c in cams),
                    "offline": sum(c.status in ("offline", "error") for c in cams)},
        "suggestions": suggestions,
    }


@router.websocket("/ws/alerts")
async def ws_alerts(ws: WebSocket, token: str):
    with SessionLocal() as db:
        try:
            user_from_token(token, db)
        except Exception:
            await ws.close(code=4401)
            return
    await broadcaster.connect(ws)
    try:
        while True:
            await ws.receive_text()  # keepalive pings from the client
    except WebSocketDisconnect:
        broadcaster.disconnect(ws)


def purge_expired(days: int) -> int:
    """Retention policy: delete incidents and evidence older than `days`."""
    cutoff = utcnow() - timedelta(days=days)
    removed = 0
    with SessionLocal() as db:
        for inc in db.query(Incident).filter(Incident.started_at < cutoff).all():
            for rel in inc.evidence or []:
                (settings.storage_dir / "evidence" / rel).unlink(missing_ok=True)
            db.delete(inc)
            removed += 1
        db.commit()
        if removed:
            audit(db, None, "retention_purge", "", f"{removed} incidents older than {days} days")
    ev_root = settings.storage_dir / "evidence"
    for folder in ev_root.iterdir():
        if folder.is_dir() and folder.name.isdigit() and folder.name < cutoff.strftime("%Y%m%d"):
            for f in folder.glob("*"):
                f.unlink(missing_ok=True)
            folder.rmdir()
    return removed
