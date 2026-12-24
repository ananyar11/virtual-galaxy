# CampusGuard AI

**AI-assisted CCTV monitoring for colleges and industrial campuses.** CampusGuard turns existing CCTV cameras into *verified, actionable* security events: restricted-zone intrusion, after-hours presence, loitering, unusual gatherings, and camera tampering or signal loss. Security staff stay in control of every decision.

> Virtual Galaxy Infotech internship use case: *"Wrong activity on a campus. Deciding what counts as wrong is part of your task."*
> Our answer: **wrong = context.** The same action can be normal or suspicious depending on *where* it happens, *when*, *for how long* and *with how many people*. Admins encode the campus's own rules per camera zone. The AI measures the situation, scores it, explains why it flagged it, and a person makes the final call.

See **[docs/FLAW_ANALYSIS.md](docs/FLAW_ANALYSIS.md)** for 26 weaknesses of the naive "YOLO + if-statement" design and how each one is handled. **[docs/BUSINESS_AND_PITCH.md](docs/BUSINESS_AND_PITCH.md)** covers the market, competitors and the sales pitch.

## What it detects

| Rule | Fires when | Example policy |
|---|---|---|
| Restricted-zone intrusion | A person's feet are inside a zone where entry is never allowed | Server room, terrace, transformer yard |
| After-hours presence | Entry to a restricted zone outside its permitted windows | Chemistry lab: Mon–Sat 08:00–18:00 |
| Loitering | One person stays in a zone longer than its limit; survives brief tracking loss | Girls' hostel gate: 120 s |
| Unusual gathering | More than N people in a zone for 2 s or more | Exam-hall corridor: more than 8 |
| Camera tamper | View blocked or uniform for 5 s or more | Any camera |
| Camera offline | No frames for 10 s; reconnects automatically | Any live camera |
| Vehicle in no-vehicle zone | A car, motorbike, bicycle, bus or truck is inside a pedestrian-only zone | Lawn, walkway, building entrance, fire lane |
| Unattended object | A backpack, handbag or suitcase stays still with nobody within reach for longer than the limit | Library, main gate, fire exit: 30–120 s |
| Running | A person moves faster than the limit in body-heights per second (walking ≈ 0.8, running ≈ 2+), so the limit works at any distance from the camera | Staircase, exam corridor, workshop |

**17 ready-made zone templates** (server room, chemistry lab, girls' hostel gate, exam corridor, library, staircase, parking lot, fire exit and more) fill in sensible rules in one click. Every value stays editable.

**Detected object types.** Vehicles and bags use classes the pretrained YOLO model already recognises from the COCO dataset: person, bicycle, car, motorcycle, bus, truck, backpack, handbag and suitcase. No extra dataset or training is needed. The OpenCV HOG fallback detects people only.

Fight detection is **deliberately not claimed**. Plain person detection cannot reliably tell a fight from play. It is on the roadmap, built on pose estimation and an action-recognition model.

## Architecture

```
CCTV (RTSP) / webcam / uploaded clip
        │  OpenCV capture → frame sampling (5 fps) → resize 640px
        ▼
YOLO11n (person class) + ByteTrack  ──fallback──▶  OpenCV HOG + IoU tracker
        │  normalised boxes + temporary track IDs
        ▼
Rule engine (pure Python, unit-tested)
   foot-point zone test · N-frame confirmation · grace period + ID re-association
   schedule windows · dwell / crowd timers · 0-100 risk score + reasons
        ▼
Incident service ── merge repeats (60 s) ── evidence frames (faces blurred)
        │                                   │
   PostgreSQL / SQLite                 WebSocket push
        ▼                                   ▼
FastAPI REST (JWT, roles, audit)  →  React dashboard (Tailwind, Chart.js, Router, Axios)
```

| Layer | Tech |
|---|---|
| Frontend | React 19, Vite, Tailwind CSS 4, Chart.js (react-chartjs-2), Axios, React Router |
| Backend | Python 3.12, FastAPI, WebSockets, Pydantic v2, SQLAlchemy 2 |
| AI / CV | Ultralytics YOLO11n, ByteTrack, OpenCV, NumPy, custom rule engine |
| Database | PostgreSQL (Docker), or SQLite with zero setup for laptop demos |
| Tests | pytest: 15 rule-engine tests plus an end-to-end API/pipeline test |

## Run it (Windows, no GPU needed)

**1. Backend**

```powershell
cd backend
```
```powershell
python -m venv .venv
```
```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

The first time a camera starts, Ultralytics downloads `yolo11n.pt` (about 5 MB). API docs are at http://127.0.0.1:8000/docs.

**2. Frontend** (second terminal)

```powershell
cd frontend
```
```powershell
npm install
```
```powershell
npm run dev
```

Open http://localhost:5173.

**Demo accounts** (created on first start; change the passwords on the Administration page):

| User | Password | Role |
|---|---|---|
| admin | admin@123 | everything |
| operator | operator@123 | watch feeds, review alerts |
| viewer | viewer@123 | alerts and statistics only, never footage |

**Optional: PostgreSQL.** Copy `backend/.env.example` to `backend/.env` and set `CG_DATABASE_URL`. Alternatively, run the whole stack in Docker:

```powershell
docker compose up --build
```

The Docker stack serves the dashboard at http://localhost:8080.

## Multi-camera campus demo

Drop several clips into [samples/](samples/README.md), named after the place they show (`library.mp4`, `hostel_gate.mp4`, `parking.mov`, ...). Then run:

```powershell
cd backend; .\.venv\Scripts\python scripts\demo_setup.py --start
```

Each clip becomes its own camera with location-specific zones: library, hostel gate, parking lot, exam corridor, lab, main gate, walkway, staircase, canteen, server room or workshop. Add `--webcam` to include your laptop camera as a live feed.

## 5-minute demo script

1. Record 30–60 s on your phone of someone walking into a lab or room doorway and standing there. Real campus footage beats stock clips.
2. **Cameras → Add camera → Recorded video**: upload the clip and set *Clip recorded at* to `22:30`.
3. Open the camera and click points on the floor area of the doorway to draw a zone. Name it *Chemistry lab*, tick *Restricted*, add the window Mon–Sat 08:00–18:00, and set *Loiter limit* to 15 s.
4. Click **Start analysis**. The live view shows boxes, track IDs and foot points.
5. Within seconds an **after-hours** alert pops up as a toast with a beep. Its severity is *high* because the clip is set at night. Later a **loitering** alert follows.
6. Open the incident: frames leading up to the alert with faces blurred, and the reasons in plain language. Click **Confirm** or **Mark false positive**.
7. **Analytics** shows precision per rule and tuning suggestions. **Administration → Audit log** shows that every view and review was recorded.
8. Cover the laptop webcam (as a webcam camera) and a **tamper** alert follows.

## Tests

```powershell
cd backend; .\.venv\Scripts\python -m pytest -q
```

## Project layout

```
backend/app/
  main.py            FastAPI app, startup, retention job
  models.py          users, cameras, zones, incidents, audit log, settings
  security.py        PBKDF2 passwords, JWT, role guards, audit helper
  routers/           auth+admin, cameras+zones+live stream, incidents+analytics+websocket
  vision/rules.py    the rule engine: what counts as wrong (pure, unit-tested)
  vision/detector.py YOLO+ByteTrack or HOG fallback
  vision/pipeline.py per-camera worker threads, evidence, tamper/offline
frontend/src/
  pages/             Dashboard, Incidents, Cameras, CameraDetail (zone editor), Analytics, Admin
  lib/               axios client, auth context, live-alert WebSocket context
docs/                flaw analysis, business case and sales pitch
```
