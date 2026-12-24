"""Turn a folder of video clips into a multi-camera campus demo.

Each clip becomes one camera at a campus location, with zones and rules for that place
(library, hostel gate, parking lot, exam corridor and so on). The filename picks the location:
`hostel_night.mp4` becomes the girls' hostel gate, `parking1.mp4` the parking lot. Clips whose
names match no location get the unused locations in order.

Usage (backend must be running):
    .venv\\Scripts\\python scripts\\demo_setup.py                # uses ..\\samples
    .venv\\Scripts\\python scripts\\demo_setup.py D:\\clips --start
    .venv\\Scripts\\python scripts\\demo_setup.py --webcam        # also add the laptop webcam
    .venv\\Scripts\\python scripts\\demo_setup.py --list          # show the locations

Zones are drawn over the lower part of each frame (where people's feet are). Open the camera in
the dashboard and redraw them to fit the real floor area.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx

VIDEO_EXT = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
MON_SAT = [0, 1, 2, 3, 4, 5]
EVERY_DAY = [0, 1, 2, 3, 4, 5, 6]

# floor-area polygons, normalised 0..1 (zone tests use people's feet, so zones cover the floor)
FULL = [[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 1.0]]
FLOOR = [[0.0, 0.4], [1.0, 0.4], [1.0, 1.0], [0.0, 1.0]]


def zone(name, polygon, **rules):
    return {"name": name, "polygon": polygon, "restricted": False, "schedule": [], "sensitivity": "medium", **rules}


# keywords, camera name, location, clip "recorded at" time, zones.
# Time limits are short so 15-30 s demo clips trigger alerts; raise them for a real deployment.
LOCATIONS = [
    (("library", "reading", "study"), "Library reading hall", "Central library, 1st floor", "22:45", [
        zone("Reading area (closes 10 PM)", FULL, restricted=True, unattended_seconds=60, running_limit=2.0,
             schedule=[{"days": EVERY_DAY, "start": "08:00", "end": "22:00"}]),
    ]),
    (("hostel", "girls", "dorm"), "Girls' hostel gate", "Hostel block C", "23:15", [
        zone("Hostel approach (curfew 10 PM)", FLOOR, restricted=True, loiter_seconds=15, sensitivity="high",
             schedule=[{"days": EVERY_DAY, "start": "06:00", "end": "22:00"}]),
    ]),
    (("parking", "car", "vehicle", "traffic"), "Main parking lot", "North parking", "23:40", [
        zone("Parking area (closed 10 PM-6 AM)", FLOOR, restricted=True, loiter_seconds=30,
             schedule=[{"days": EVERY_DAY, "start": "06:00", "end": "22:00"}]),
    ]),
    (("corridor", "exam", "hallway", "hall"), "Exam hall corridor", "Academic block, 2nd floor", "10:30", [
        zone("Corridor (exam in progress)", FULL, crowd_limit=4, running_limit=2.0),
    ]),
    (("lab", "computer", "chem"), "Computer lab B-204", "Academic block B", "22:30", [
        zone("Lab floor", FLOOR, restricted=True, sensitivity="high",
             schedule=[{"days": MON_SAT, "start": "08:00", "end": "18:00"}]),
    ]),
    (("gate", "entrance", "entry", "security", "turnstile"), "Main gate turnstiles", "Campus main entrance", "23:30", [
        zone("Turnstiles (closed 10 PM-6 AM)", FLOOR, restricted=True, loiter_seconds=10, unattended_seconds=60,
             schedule=[{"days": EVERY_DAY, "start": "06:00", "end": "22:00"}]),
    ]),
    (("walk", "lawn", "path", "street", "road"), "Inner campus road", "Between blocks A and B", "21:30", [
        zone("Pedestrian-only zone", FULL, vehicles_prohibited=True, unattended_seconds=90),
    ]),
    (("stair", "steps"), "Staircase B", "Academic block B", "11:00", [
        zone("Stairs", FULL, running_limit=1.5, crowd_limit=10),
    ]),
    (("canteen", "cafeteria", "mess", "crowd"), "Canteen", "Student centre", "13:30", [
        zone("Seating area", FULL, crowd_limit=8, sensitivity="low", unattended_seconds=180),
    ]),
    (("server", "store", "terrace", "roof"), "Server room", "Admin block, basement", "02:10", [
        zone("Server room", FLOOR, restricted=True, sensitivity="high"),
    ]),
    (("workshop", "machine", "factory", "industrial"), "Mechanical workshop", "Workshop block", "19:30", [
        zone("Machine floor", FLOOR, restricted=True, running_limit=1.8,
             schedule=[{"days": MON_SAT, "start": "08:00", "end": "17:00"}]),
    ]),
]


def pick_locations(files: list[Path]):
    used, plan, leftovers = set(), [], []
    for f in files:
        name = f.stem.lower()
        idx = next((i for i, loc in enumerate(LOCATIONS) if i not in used and any(k in name for k in loc[0])), None)
        if idx is None:
            leftovers.append(f)
        else:
            used.add(idx)
            plan.append((f, LOCATIONS[idx]))
    free = [loc for i, loc in enumerate(LOCATIONS) if i not in used]
    for f, loc in zip(leftovers, free):
        plan.append((f, loc))
    for f in leftovers[len(free):]:
        print(f"  skipped {f.name}: more clips than locations")
    return plan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", nargs="?", default=str(Path(__file__).resolve().parents[2] / "samples"))
    ap.add_argument("--api", default="http://127.0.0.1:8000/api")
    ap.add_argument("--user", default="admin")
    ap.add_argument("--password", default="admin@123")
    ap.add_argument("--start", action="store_true", help="start analysis on every new camera")
    ap.add_argument("--webcam", action="store_true", help="also add webcam 0 as 'Security desk webcam'")
    ap.add_argument("--list", action="store_true", help="list the campus locations and exit")
    a = ap.parse_args()

    if a.list:
        for keys, name, where, at, zones in LOCATIONS:
            print(f"{name:28} filename contains: {', '.join(keys)}")
            for z in zones:
                rules = [k for k in ("restricted", "loiter_seconds", "crowd_limit", "vehicles_prohibited",
                                     "unattended_seconds", "running_limit") if z.get(k)]
                print(f"    zone '{z['name']}': {', '.join(rules)}")
        return

    folder = Path(a.folder)
    files = sorted(p for p in folder.glob("*") if p.suffix.lower() in VIDEO_EXT) if folder.is_dir() else []
    if not files and not a.webcam:
        sys.exit(f"No video clips found in {folder}. Put .mp4/.avi/.mov files there (see samples/README.md).")

    c = httpx.Client(base_url=a.api, timeout=300)
    r = c.post("/auth/login", data={"username": a.user, "password": a.password})
    if r.status_code != 200:
        sys.exit(f"Login failed ({r.status_code}). Is the backend running at {a.api}?")
    c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
    existing = {cam["name"] for cam in c.get("/cameras").json()}

    created = []
    for f, (_, name, where, at, zones) in pick_locations(files):
        if name in existing:
            print(f"  {name}: already exists, skipped")
            continue
        print(f"  {f.name} -> {name} (clip time {at}) ...", end=" ", flush=True)
        with f.open("rb") as fh:
            r = c.post("/cameras/upload", files={"file": (f.name, fh)},
                       data={"name": name, "location": where, "simulate_time": at, "process_fps": "4"})
        if r.status_code != 201:
            print(f"failed: {r.text[:200]}")
            continue
        cam = r.json()
        for z in zones:
            zr = c.post(f"/cameras/{cam['id']}/zones", json=z)
            if zr.status_code != 201:
                print(f"\n    zone '{z['name']}' failed: {zr.text[:200]}")
        created.append(cam["id"])
        print(f"camera #{cam['id']}, {len(zones)} zone(s)")

    if a.webcam and "Security desk webcam" not in existing:
        r = c.post("/cameras", json={"name": "Security desk webcam", "location": "Security office",
                                     "source_type": "webcam", "source": "0", "process_fps": 5})
        if r.status_code == 201:
            cam = r.json()
            c.post(f"/cameras/{cam['id']}/zones", json=zone("Desk area", FLOOR, loiter_seconds=30, crowd_limit=3,
                                                         unattended_seconds=20))
            created.append(cam["id"])
            print(f"  webcam 0 -> Security desk webcam (camera #{cam['id']})")

    if a.start:
        for cid in created:
            c.post(f"/cameras/{cid}/start")
        print(f"Started {len(created)} camera(s).")
    print(f"Done: {len(created)} new camera(s). Open http://localhost:5173/cameras")


if __name__ == "__main__":
    main()
