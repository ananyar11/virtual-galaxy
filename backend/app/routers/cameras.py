import asyncio
import re
import shutil
import uuid
from pathlib import Path

import cv2
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..models import Camera, User, Zone
from ..schemas import CameraCreate, CameraUpdate, ZoneCreate, ZoneOut
from ..security import audit, current_user, current_user_query, require
from ..serializers import camera_dict
from ..vision.pipeline import grab_snapshot, manager

router = APIRouter(prefix="/api/cameras", tags=["cameras & zones"])
VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}


def _get(db: Session, camera_id: int) -> Camera:
    cam = db.get(Camera, camera_id)
    if not cam:
        raise HTTPException(404, "Camera not found")
    return cam


@router.get("")
def list_cameras(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return [camera_dict(c, manager.stats(c.id)) for c in db.query(Camera).order_by(Camera.id).all()]


@router.post("", status_code=201)
def create_camera(body: CameraCreate, db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    if body.source_type == "webcam" and not body.source.isdigit():
        raise HTTPException(422, "Webcam source must be a device index such as 0")
    if body.source_type == "rtsp" and not body.source.lower().startswith(("rtsp://", "http://", "https://")):
        raise HTTPException(422, "Stream source must be an rtsp:// or http(s):// URL")
    if body.source_type == "file":
        raise HTTPException(422, "Use POST /api/cameras/upload for video files")
    cam = Camera(**body.model_dump())
    db.add(cam)
    db.commit()
    audit(db, admin, "camera_created", cam.name, cam.source_type)
    return camera_dict(cam)


@router.post("/upload", status_code=201)
def upload_camera(name: str = Form(...), location: str = Form(""), simulate_time: str = Form(""),
                  process_fps: float = Form(5.0), file: UploadFile = File(...),
                  db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in VIDEO_EXT:
        raise HTTPException(422, f"Unsupported video type {ext}")
    stem = re.sub(r"[^A-Za-z0-9_-]+", "_", Path(file.filename).stem)[:50] or "video"
    dest = settings.storage_dir / "uploads" / f"{uuid.uuid4().hex[:8]}_{stem}{ext}"  # keep a readable name
    with dest.open("wb") as f:
        shutil.copyfileobj(file.file, f)
    cap = cv2.VideoCapture(str(dest))
    ok, _ = cap.read()
    cap.release()
    if not ok:
        dest.unlink(missing_ok=True)
        raise HTTPException(422, "OpenCV could not decode this video")
    body = CameraCreate(name=name, location=location, simulate_time=simulate_time or None,
                        process_fps=process_fps, source_type="file", source=str(dest))
    cam = Camera(**body.model_dump())
    db.add(cam)
    db.commit()
    audit(db, admin, "camera_created", cam.name, f"upload {file.filename}")
    return camera_dict(cam)


@router.patch("/{camera_id}")
def update_camera(camera_id: int, body: CameraUpdate, db: Session = Depends(get_db),
                  admin: User = Depends(require("admin"))):
    cam = _get(db, camera_id)
    data = body.model_dump(exclude_unset=True)
    if "simulate_time" in data and data["simulate_time"] == "":
        data["simulate_time"] = None
    for k, v in data.items():
        setattr(cam, k, v)
    db.commit()
    audit(db, admin, "camera_updated", cam.name, str(data))
    if manager.get(cam.id):  # fps / simulated time need a restart to take effect
        manager.stop(cam.id)
        manager.start(cam.id)
    return camera_dict(cam, manager.stats(cam.id))


@router.delete("/{camera_id}", status_code=204)
def delete_camera(camera_id: int, db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    cam = _get(db, camera_id)
    manager.stop(cam.id)
    db.delete(cam)
    db.commit()
    audit(db, admin, "camera_deleted", cam.name)
    if cam.source_type == "file" and Path(cam.source).parent == settings.storage_dir / "uploads":
        try:
            Path(cam.source).unlink(missing_ok=True)  # uploaded copy only; never the user's original
        except OSError:  # Windows: worker may still hold the file for a moment
            pass


@router.post("/{camera_id}/start")
def start_camera(camera_id: int, db: Session = Depends(get_db), user: User = Depends(require("admin", "operator"))):
    cam = _get(db, camera_id)
    manager.start(cam.id)
    audit(db, user, "camera_started", cam.name)
    return {"ok": True}


@router.post("/{camera_id}/stop")
def stop_camera(camera_id: int, db: Session = Depends(get_db), user: User = Depends(require("admin", "operator"))):
    cam = _get(db, camera_id)
    manager.stop(cam.id)
    cam.status = "stopped"
    db.commit()
    audit(db, user, "camera_stopped", cam.name)
    return {"ok": True}


@router.get("/{camera_id}/snapshot")
def snapshot(camera_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    frame = grab_snapshot(_get(db, camera_id))
    if frame is None:
        raise HTTPException(503, "Could not read a frame from this source")
    return Response(cv2.imencode(".jpg", frame)[1].tobytes(), media_type="image/jpeg")


@router.get("/{camera_id}/stream")
async def stream(camera_id: int, db: Session = Depends(get_db), user: User = Depends(current_user_query)):
    _get(db, camera_id)
    audit(db, user, "live_view", f"camera {camera_id}")

    async def gen():
        last = None
        idle = 0
        while idle < 600:
            w = manager.get(camera_id)
            jpg = w.latest_jpeg if w else None
            if jpg is not None and jpg is not last:
                last, idle = jpg, 0
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
            else:
                idle += 1
            await asyncio.sleep(0.05)

    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame")


# ------------------------------------------------------------------ zones
def _require_rule(body: ZoneCreate):
    if not (body.restricted or body.loiter_seconds or body.crowd_limit or body.vehicles_prohibited
            or body.unattended_seconds or body.running_limit):
        raise HTTPException(422, "A zone needs at least one rule: restricted, loitering, crowd limit, "
                                 "no vehicles, unattended objects or no running")


@router.get("/{camera_id}/zones", response_model=list[ZoneOut])
def list_zones(camera_id: int, db: Session = Depends(get_db), _: User = Depends(current_user)):
    _get(db, camera_id)
    return db.query(Zone).filter(Zone.camera_id == camera_id).order_by(Zone.id).all()


@router.post("/{camera_id}/zones", response_model=ZoneOut, status_code=201)
def create_zone(camera_id: int, body: ZoneCreate, db: Session = Depends(get_db),
                admin: User = Depends(require("admin"))):
    _get(db, camera_id)
    _require_rule(body)
    data = body.model_dump()
    z = Zone(camera_id=camera_id, **data)
    db.add(z)
    db.commit()
    audit(db, admin, "zone_created", z.name, f"camera {camera_id}")
    manager.reload(camera_id)
    return z


@router.put("/{camera_id}/zones/{zone_id}", response_model=ZoneOut)
def update_zone(camera_id: int, zone_id: int, body: ZoneCreate, db: Session = Depends(get_db),
                admin: User = Depends(require("admin"))):
    z = db.get(Zone, zone_id)
    if not z or z.camera_id != camera_id:
        raise HTTPException(404, "Zone not found")
    _require_rule(body)
    for k, v in body.model_dump().items():
        setattr(z, k, v)
    db.commit()
    audit(db, admin, "zone_updated", z.name, body.model_dump_json())
    manager.reload(camera_id)
    return z


@router.delete("/{camera_id}/zones/{zone_id}", status_code=204)
def delete_zone(camera_id: int, zone_id: int, db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    z = db.get(Zone, zone_id)
    if not z or z.camera_id != camera_id:
        raise HTTPException(404, "Zone not found")
    db.delete(z)
    db.commit()
    audit(db, admin, "zone_deleted", z.name)
    manager.reload(camera_id)
