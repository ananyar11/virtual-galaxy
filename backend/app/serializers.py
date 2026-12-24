import re

from .models import Camera, Incident


def _safe_source(cam: Camera) -> str:
    if cam.source_type == "file":
        return cam.source.replace("\\", "/").split("/")[-1]
    return re.sub(r"//[^/@]+@", "//***@", cam.source)  # never leak RTSP credentials to the browser


def incident_dict(inc: Incident) -> dict:
    return {
        "id": inc.id, "camera_id": inc.camera_id, "camera_name": inc.camera.name if inc.camera else "",
        "zone_id": inc.zone_id, "zone_name": inc.zone.name if inc.zone else None, "rule": inc.rule,
        "severity": inc.severity, "score": inc.score, "title": inc.title, "reasons": inc.reasons or [],
        "person_count": inc.person_count, "occurrences": inc.occurrences, "confidence": inc.confidence,
        "evidence": inc.evidence or [], "status": inc.status, "review_note": inc.review_note,
        "reviewed_by": inc.reviewed_by, "reviewed_at": inc.reviewed_at, "acknowledged_at": inc.acknowledged_at,
        "started_at": inc.started_at, "last_seen_at": inc.last_seen_at,
    }


def camera_dict(cam: Camera, stats: dict | None = None) -> dict:
    return {
        "id": cam.id, "name": cam.name, "location": cam.location, "source_type": cam.source_type,
        "source": _safe_source(cam),
        "process_fps": cam.process_fps, "loop_video": cam.loop_video, "simulate_time": cam.simulate_time,
        "enabled": cam.enabled, "status": cam.status, "last_heartbeat": cam.last_heartbeat,
        "zone_count": len(cam.zones), "stats": stats or {},
    }
