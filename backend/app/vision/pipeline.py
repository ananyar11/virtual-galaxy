"""Per-camera processing threads: capture -> sample -> detect/track -> rules -> incidents + live view."""
from __future__ import annotations

import logging
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timedelta

import cv2
import numpy as np

from ..config import settings
from ..database import SessionLocal
from ..events import broadcaster
from ..models import Camera, Incident, Zone, utcnow
from ..runtime import get_runtime
from ..serializers import incident_dict
from .detector import make_tracker
from .rules import BAGS, PERSON, VEHICLES, Event, RuleEngine, Track, ZoneRule, camera_event

log = logging.getLogger("campusguard.pipeline")

ZONE_COLORS = {"restricted": (60, 60, 230), "loiter": (40, 170, 245), "crowd": (230, 160, 60),
               "safety": (200, 90, 160)}
_tracker_lock = threading.Lock()  # model construction is not thread safe on first weight download


def zone_rules(db, camera_id: int) -> list[ZoneRule]:
    zones = db.query(Zone).filter(Zone.camera_id == camera_id).all()
    return [ZoneRule(id=z.id, name=z.name, polygon=z.polygon, restricted=z.restricted, schedule=z.schedule or [],
                     loiter_seconds=z.loiter_seconds, crowd_limit=z.crowd_limit, sensitivity=z.sensitivity,
                     active=z.active, vehicles_prohibited=bool(z.vehicles_prohibited),
                     unattended_seconds=z.unattended_seconds, running_limit=z.running_limit) for z in zones]


def _zone_color(z: ZoneRule):
    if z.restricted:
        return ZONE_COLORS["restricted"]
    if z.loiter_seconds:
        return ZONE_COLORS["loiter"]
    if z.vehicles_prohibited or z.unattended_seconds or z.running_limit:
        return ZONE_COLORS["safety"]
    return ZONE_COLORS["crowd"]


CLASS_COLORS = {"person": (80, 220, 80), "vehicle": (230, 200, 40), "bag": (220, 80, 220)}


def _class_color(cls: str):
    if cls in VEHICLES:
        return CLASS_COLORS["vehicle"]
    if cls in BAGS:
        return CLASS_COLORS["bag"]
    return CLASS_COLORS["person"]


def draw_overlay(frame: np.ndarray, zones: list[ZoneRule], tracks: list[Track], highlight: set[int] = frozenset(),
                 blur_people: bool = False) -> np.ndarray:
    img = frame.copy()
    h, w = img.shape[:2]
    if blur_people:  # privacy: blur head/upper body so evidence shows *what happened*, not *who*
        for tr in tracks:
            if tr.cls != PERSON:
                continue
            x1, y1, x2, y2 = (int(tr.bbox[0] * w), int(tr.bbox[1] * h), int(tr.bbox[2] * w), int(tr.bbox[3] * h))
            hy2 = y1 + max(4, int((y2 - y1) * 0.28))
            x1, y1, x2, hy2 = max(0, x1), max(0, y1), min(w, x2), min(h, hy2)
            if x2 - x1 > 2 and hy2 - y1 > 2:
                roi = img[y1:hy2, x1:x2]
                img[y1:hy2, x1:x2] = cv2.GaussianBlur(roi, (0, 0), sigmaX=max(4, (x2 - x1) / 4))
    overlay = img.copy()
    for z in zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z.polygon], np.int32)
        cv2.fillPoly(overlay, [pts], _zone_color(z))
    img = cv2.addWeighted(overlay, 0.18, img, 0.82, 0)
    for z in zones:
        pts = np.array([[int(x * w), int(y * h)] for x, y in z.polygon], np.int32)
        cv2.polylines(img, [pts], True, _zone_color(z), 2)
        cv2.putText(img, z.name, tuple(pts[0] + [4, 16]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, _zone_color(z), 1, cv2.LINE_AA)
    for tr in tracks:
        x1, y1, x2, y2 = (int(tr.bbox[0] * w), int(tr.bbox[1] * h), int(tr.bbox[2] * w), int(tr.bbox[3] * h))
        col = (0, 0, 255) if tr.id in highlight else _class_color(tr.cls)
        cv2.rectangle(img, (x1, y1), (x2, y2), col, 2)
        cv2.circle(img, ((x1 + x2) // 2, y2), 4, col, -1)  # foot point used for zone tests
        label = f"#{tr.id} {tr.conf:.2f}" if tr.cls == PERSON else f"#{tr.id} {tr.cls} {tr.conf:.2f}"
        cv2.putText(img, label, (x1, max(12, y1 - 5)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, col, 1,
                    cv2.LINE_AA)
    return img


class CameraWorker(threading.Thread):
    def __init__(self, camera_id: int):
        super().__init__(daemon=True, name=f"camera-{camera_id}")
        self.camera_id = camera_id
        self.stop_event = threading.Event()
        self.reload_event = threading.Event()
        self.latest_jpeg: bytes | None = None
        self.latest_raw: np.ndarray | None = None
        self.stats = {"fps": 0.0, "people": 0, "detector": "", "frames": 0}
        self.zones: list[ZoneRule] = []

    # ---------------------------------------------------------------- setup
    def _load(self):
        with SessionLocal() as db:
            cam = db.get(Camera, self.camera_id)
            self.zones = zone_rules(db, self.camera_id)
            self.rt = get_runtime(db)
            return cam

    def _open(self, cam: Camera):
        src = int(cam.source) if cam.source_type == "webcam" else cam.source
        cap = cv2.VideoCapture(src)
        if cam.source_type == "rtsp":
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)  # always analyse the newest frame, not a stale queue
        return cap

    def _set_status(self, status: str):
        with SessionLocal() as db:
            cam = db.get(Camera, self.camera_id)
            if cam:
                cam.status = status
                cam.last_heartbeat = utcnow()
                db.commit()
        broadcaster.publish("camera_status", {"camera_id": self.camera_id, "status": status, "stats": self.stats})

    # ---------------------------------------------------------------- main loop
    def run(self):
        try:
            self._run()
        except Exception:
            log.exception("camera %s crashed", self.camera_id)
            self._set_status("error")

    def _run(self):
        cam = self._load()
        if cam is None:
            return
        with _tracker_lock:
            tracker = make_tracker()
        self.stats["detector"] = tracker.name
        engine = RuleEngine(self.zones, confirm_frames=self.rt["confirm_frames"], grace_seconds=settings.grace_seconds,
                            min_confidence=self.rt["min_confidence"])
        cap = self._open(cam)
        is_file = cam.source_type == "file"
        step = 1.0 / cam.process_fps
        pre_roll: deque = deque(maxlen=int(cam.process_fps * 4) + 1)
        sim_base = None
        if cam.simulate_time:
            hh, mm = map(int, cam.simulate_time.split(":"))
            sim_base = datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
        wall0, loop_offset, last_video_t = time.monotonic(), 0.0, -1e9
        last_beat, fps_t, fps_n = 0.0, time.monotonic(), 0
        offline_since, offline_alerted, dark_since, tamper_alerted = None, False, None, False
        self._set_status("running")

        while not self.stop_event.is_set():
            if self.reload_event.is_set():
                self.reload_event.clear()
                cam = self._load() or cam
                engine.set_zones(self.zones)
                engine.confirm_frames, engine.min_conf = self.rt["confirm_frames"], self.rt["min_confidence"]

            ok, frame = cap.read()
            if not ok:
                if is_file and cam.loop_video:
                    loop_offset = last_video_t + step
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                if is_file:
                    break
                # live feed lost: report once, keep retrying (network blips are common on campus LANs)
                offline_since = offline_since or time.monotonic()
                if not offline_alerted and time.monotonic() - offline_since > 10:
                    offline_alerted = True
                    self._set_status("offline")
                    self._emit(camera_event("offline", "No frames received for 10s", self._now(sim_base, 0)), None, [])
                time.sleep(2)
                cap.release()
                cap = self._open(cam)
                continue
            if offline_alerted:
                offline_alerted, offline_since = False, None
                self._set_status("running")

            # ---- timeline + frame sampling
            if is_file:
                video_t = cap.get(cv2.CAP_PROP_POS_MSEC) / 1000.0 + loop_offset
                if video_t - last_video_t < step * 0.95:
                    continue  # skip frames we do not need to analyse
                lag = video_t - (time.monotonic() - wall0)
                if lag > 0:
                    time.sleep(min(lag, 1.0))  # play recorded footage at real speed
                elif lag < -5:
                    wall0 = time.monotonic() - video_t  # CPU too slow: don't spiral, just keep up
            else:
                video_t = time.monotonic() - wall0
                if video_t - last_video_t < step * 0.95:
                    continue
            last_video_t = video_t
            now = self._now(sim_base, video_t)

            h, w = frame.shape[:2]
            if w > settings.infer_width:
                frame = cv2.resize(frame, (settings.infer_width, int(h * settings.infer_width / w)))

            # ---- tamper detection: lens covered, sprayed, or turned to face a wall
            if float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).std()) < settings.tamper_std_threshold:
                dark_since = dark_since if dark_since is not None else video_t
                if not tamper_alerted and video_t - dark_since >= settings.tamper_seconds:
                    tamper_alerted = True
                    self._emit(camera_event("tamper", f"View nearly uniform for {settings.tamper_seconds:.0f}s+",
                                            now), frame, [])
            else:
                dark_since, tamper_alerted = None, False

            engine.aspect = frame.shape[1] / frame.shape[0]
            tracks = tracker(frame, self.rt["min_confidence"])
            events = engine.update(tracks, video_t, now)
            pre_roll.append((video_t, frame, tracks))

            highlight = {tid for e in events for tid in e.track_ids}
            view = draw_overlay(frame, self.zones, tracks, highlight)
            cv2.putText(view, f"{now:%a %H:%M:%S}  {tracker.name}", (8, view.shape[0] - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1, cv2.LINE_AA)
            self.latest_raw = frame
            self.latest_jpeg = cv2.imencode(".jpg", view, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes()

            for ev in events:
                self._emit(ev, frame, tracks, pre_roll)

            fps_n += 1
            self.stats["frames"] += 1
            self.stats["people"] = sum(tr.cls == PERSON for tr in tracks)
            self.stats["objects"] = len(tracks) - self.stats["people"]
            if time.monotonic() - fps_t >= 2:
                self.stats["fps"] = round(fps_n / (time.monotonic() - fps_t), 1)
                fps_t, fps_n = time.monotonic(), 0
            if time.monotonic() - last_beat > 5:
                last_beat = time.monotonic()
                self._set_status("running")

        cap.release()
        self._set_status("stopped")

    @staticmethod
    def _now(sim_base, video_t: float) -> datetime:
        return sim_base + timedelta(seconds=video_t) if sim_base else datetime.now()

    # ---------------------------------------------------------------- incidents
    def _save_evidence(self, ev: Event, frame, tracks, pre_roll) -> list[str]:
        if frame is None:
            return []
        blur = self.rt["blur_people_in_evidence"]
        zones = [z for z in self.zones if z.id == ev.zone_id] or self.zones
        frames = []
        if pre_roll:  # up to 3 earlier frames, ~1s apart, so a reviewer sees what led up to the alert
            t_now = pre_roll[-1][0]
            for target in (3, 2, 1):
                cand = min(pre_roll, key=lambda p: abs((t_now - p[0]) - target))
                if t_now - cand[0] >= 0.5 and all(cand is not f for f in frames):
                    frames.append(cand)
        frames.append((0, frame, tracks))
        paths = []
        day = datetime.now().strftime("%Y%m%d")
        folder = settings.storage_dir / "evidence" / day
        folder.mkdir(parents=True, exist_ok=True)
        for _, f, trs in frames:
            img = draw_overlay(f, zones, trs, set(ev.track_ids), blur_people=blur)
            name = f"{uuid.uuid4().hex[:12]}.jpg"
            cv2.imwrite(str(folder / name), img, [cv2.IMWRITE_JPEG_QUALITY, 80])
            paths.append(f"{day}/{name}")
        return paths

    def _emit(self, ev: Event, frame, tracks, pre_roll=None):
        with SessionLocal() as db:
            cutoff = utcnow() - timedelta(seconds=settings.incident_merge_seconds)
            existing = (db.query(Incident)
                        .filter(Incident.camera_id == self.camera_id, Incident.zone_id == ev.zone_id,
                                Incident.rule == ev.rule, Incident.status.in_(["new", "acknowledged"]),
                                Incident.last_seen_at >= cutoff)
                        .order_by(Incident.id.desc()).first())
            if existing:  # merge instead of flooding the operator with duplicates
                existing.occurrences += 1
                existing.last_seen_at = utcnow()
                existing.person_count = max(existing.person_count, ev.person_count)
                existing.track_ids = sorted(set(existing.track_ids or []) | set(ev.track_ids))
                if ev.score > existing.score:
                    existing.score, existing.severity, existing.reasons = ev.score, ev.severity, ev.reasons
                db.commit()
                db.refresh(existing)
                broadcaster.publish("incident_updated", incident_dict(existing))
                return
            inc = Incident(camera_id=self.camera_id, zone_id=ev.zone_id, rule=ev.rule, severity=ev.severity,
                           score=ev.score, title=ev.title, reasons=ev.reasons, track_ids=ev.track_ids,
                           person_count=ev.person_count, confidence=ev.confidence,
                           evidence=self._save_evidence(ev, frame, tracks, pre_roll))
            db.add(inc)
            db.commit()
            db.refresh(inc)
            log.info("incident %s: %s (%s)", inc.id, inc.title, inc.severity)
            broadcaster.publish("incident_created", incident_dict(inc))


class CameraManager:
    def __init__(self):
        self.workers: dict[int, CameraWorker] = {}

    def start(self, camera_id: int):
        w = self.workers.get(camera_id)
        if w and w.is_alive():
            return
        w = CameraWorker(camera_id)
        self.workers[camera_id] = w
        w.start()

    def stop(self, camera_id: int):
        w = self.workers.pop(camera_id, None)
        if w:
            w.stop_event.set()

    def reload(self, camera_id: int):
        w = self.workers.get(camera_id)
        if w:
            w.reload_event.set()

    def get(self, camera_id: int) -> CameraWorker | None:
        w = self.workers.get(camera_id)
        return w if w and w.is_alive() else None

    def stats(self, camera_id: int) -> dict:
        w = self.get(camera_id)
        return dict(w.stats) if w else {}

    def stop_all(self):
        for cid in list(self.workers):
            self.stop(cid)


manager = CameraManager()


def grab_snapshot(cam: Camera) -> np.ndarray | None:
    """First frame of a source, for drawing zones while the camera is not running."""
    w = manager.get(cam.id)
    if w is not None and w.latest_raw is not None:
        return w.latest_raw
    src = int(cam.source) if cam.source_type == "webcam" else cam.source
    cap = cv2.VideoCapture(src)
    ok, frame = cap.read()
    cap.release()
    if not ok:
        return None
    h, wd = frame.shape[:2]
    if wd > settings.infer_width:
        frame = cv2.resize(frame, (settings.infer_width, int(h * settings.infer_width / wd)))
    return frame
