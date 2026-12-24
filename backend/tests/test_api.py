import time

import cv2
import numpy as np
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def _video(path, frames=40, dark=False):
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
    for i in range(frames):
        img = np.zeros((240, 320, 3), np.uint8) if dark else np.random.randint(0, 255, (240, 320, 3), np.uint8)
        vw.write(img)
    vw.release()


def login(c, user="admin", pw="admin@123"):
    r = c.post("/api/auth/login", data={"username": user, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_end_to_end_flow(tmp_path):
    with TestClient(app) as c:
        assert c.post("/api/auth/login", data={"username": "admin", "password": "nope"}).status_code == 401
        h = login(c)
        viewer = login(c, "viewer", "viewer@123")

        vid = tmp_path / "dark.avi"
        _video(vid, frames=120, dark=True)
        with vid.open("rb") as f:
            r = c.post("/api/cameras/upload", headers=h, files={"file": ("dark.avi", f, "video/x-msvideo")},
                       data={"name": "Gate cam", "location": "Main gate", "process_fps": "10"})
        assert r.status_code == 201, r.text
        cam = r.json()
        assert c.post("/api/cameras/upload", headers=viewer, files={"file": ("x.avi", b"", "video/x-msvideo")},
                      data={"name": "x"}).status_code == 403

        assert c.get(f"/api/cameras/{cam['id']}/snapshot", headers=h).status_code == 200
        zone = {"name": "Lab", "polygon": [[0, 0], [1, 0], [1, 1]], "restricted": True}
        assert c.post(f"/api/cameras/{cam['id']}/zones", headers=h, json=zone).status_code == 201
        bad = {"name": "Nothing", "polygon": [[0, 0], [1, 0], [1, 1]]}
        assert c.post(f"/api/cameras/{cam['id']}/zones", headers=h, json=bad).status_code == 422

        # dark video -> tamper incident from the real pipeline
        assert c.post(f"/api/cameras/{cam['id']}/start", headers=h).status_code == 200
        deadline = time.time() + 30
        incs = []
        while time.time() < deadline and not incs:
            time.sleep(0.5)
            incs = c.get("/api/incidents?rule=tamper", headers=h).json()
        c.post(f"/api/cameras/{cam['id']}/stop", headers=h)
        assert incs, "expected a tamper incident"
        inc = incs[0]
        assert inc["evidence"]
        assert c.get(f"/api/incidents/{inc['id']}", headers=viewer).json()["evidence"] == []
        token = h["Authorization"].split()[1]
        assert c.get(f"/api/evidence/{inc['evidence'][0]}?token={token}").status_code == 200

        assert c.post(f"/api/incidents/{inc['id']}/review", headers=viewer, json={"status": "confirmed"}).status_code == 403
        r = c.post(f"/api/incidents/{inc['id']}/review", headers=h, json={"status": "confirmed", "note": "lens covered"})
        assert r.status_code == 200 and r.json()["status"] == "confirmed"
        assert c.post(f"/api/incidents/{inc['id']}/review", headers=h, json={"status": "false_positive"}).status_code == 409

        s = c.get("/api/analytics/summary", headers=h).json()
        assert s["precision"]["tamper"]["precision"] == 1.0
        actions = {a["action"] for a in c.get("/api/audit", headers=h).json()}
        assert {"login", "login_failed", "zone_created", "incident_confirmed"} <= actions
        assert settings.storage_dir.exists()
