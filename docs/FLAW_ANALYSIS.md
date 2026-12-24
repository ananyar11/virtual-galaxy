# CampusGuard AI: flaws in the first plan, and how the build fixes them

The problem statement says: *"How will you detect wrong activity? Deciding what counts as wrong is part of your task."*

The first plan was **YOLO detects people → ByteTrack follows them → an if-statement raises an alert → a dashboard shows it.** That pipeline demos well on a clean clip. On a real campus it fails in predictable ways. The table lists each weakness, what it would cause, and what this build does about it. Every fix is in the code, and the file is named.

## 1. What counts as "wrong"

| # | Flaw in the naive design | What goes wrong on a campus | Fix in this build | Where |
|---|---|---|---|---|
| 1 | "Wrong" is a fixed label on an action (running = bad, standing = bad) | A student running to class gets flagged. A person calmly walking into the server room at 2 a.m. does not. | Wrongness is defined by **context, not the action**: *where* (zone polygon), *when* (permitted-access schedule per zone), *how long* (loiter limit), and *how many* (crowd limit). A zone with no rule never alerts. | `vision/rules.py`, Zone model |
| 2 | Binary alert: wrong or not wrong | Every alert looks equally urgent, so guards learn to ignore them | A 0–100 **risk score** gives a severity (low → critical). Night-time, more than one person, a high-sensitivity zone, and a restricted zone all raise it. Low detector confidence lowers it. | `score_event()` in `rules.py` |
| 3 | Black-box alerts | The guard cannot tell why the system fired, so they cannot judge it | Each incident carries **plain-language reasons**, e.g. *"Entered restricted zone 'Chem lab' at Wed 23:10; access allowed Mon–Fri 08:00–18:00"*, *"Occurred at night"*, *"Low detection confidence (0.52), verify footage"* | `Incident.reasons` |
| 4 | Authorised people are flagged the same as intruders | Lab assistants generate alerts all day | Each restricted zone has **permitted-access windows**, and overnight windows are supported. Inside a window, entry is normal. Outside it, the alert is *after-hours*. With no window at all, it is *intrusion*. | `within_schedule()` |

## 2. Detection accuracy and false alarms

| # | Flaw | Consequence | Fix | Where |
|---|---|---|---|---|
| 5 | The zone test uses the **centre of the bounding box** | Someone standing *in front of* a lab door (their head overlaps the doorway in the image) counts as "inside the lab" | The **foot point** (bottom-centre of the box) decides membership. The live view draws it as a dot, so admins learn to trace the *floor* area. | `foot_point()` |
| 6 | One detection fires an alert | A shadow, poster or reflection that YOLO reads as a person for a single frame raises a false intrusion | **N-frame confirmation** (default 3 processed frames) plus a **minimum confidence**. Both can be tuned live. Per-zone sensitivity adjusts the number of frames. | `RuleEngine`, Settings page |
| 7 | **ByteTrack ID switches**: after an occlusion, a person comes back with a new ID | Loitering timers restart, so a person who has loitered for 10 minutes is never flagged | A **grace period** (3 s) plus **spatial re-association**: a new ID that appears near a just-lost track inherits its dwell time. The incident then says *"tracking briefly lost and re-acquired; dwell time carried over"*. | `_reassociate()`, covered by a unit test |
| 8 | Crowd counts spike for one frame | False "gathering" alerts | The crowd must stay over the limit for 2 s before an alert fires | `_check_crowding()` |
| 9a | Running speed measured in pixels per second | A person close to the camera "runs" at walking pace, while a sprinter far away looks slow | Speed is measured in **body heights per second**, corrected for the frame's aspect ratio, and must stay above the limit for 3 frames | `RuleEngine.speed()` |
| 9b | A bag counts as "unattended" whenever it is detected | Every student carrying a backpack triggers an alert | A bag must be **stationary** (it moves less than 4% of the frame) **and** have **no person within reach** for the full limit. Bags get a 3× longer grace period because detectors flicker on small objects. | `_check_unattended()` |
| 9 | Zones are stored in pixels | Changing the camera resolution or stream profile silently breaks every zone | Polygons are stored **normalised (0–1)** | Zone schema |

## 3. Alert fatigue and operations

| # | Flaw | Consequence | Fix | Where |
|---|---|---|---|---|
| 10 | Every frame that matches a rule creates an alert | 300 alerts for one event, and guards mute the system | A track alerts **once per zone per rule**. Repeats of the same zone and rule within 60 s **merge** into one incident with an occurrence counter. | `_emit()` in `pipeline.py` |
| 11 | Alerts only appear in a list someone has to refresh | Incidents are noticed late | **WebSocket push** with a toast and an audible beep for high and critical alerts. The browser reconnects automatically with backoff. | `events.py`, `alerts.jsx` |
| 12 | The AI "decides" | Students could be disciplined because of a model error | **Human-in-the-loop**: incidents move through `new → acknowledged → confirmed / false positive → resolved`. Every step is logged with who made it and their note. The UI states that the AI only raises a flag. | `/incidents/{id}/review` |
| 13 | No way to know whether the system works | The college cannot tell whether it is worth paying for | Reviewer verdicts give **precision per rule**, the overall precision and the **mean time to acknowledge**. A zone where at least half of the reviewed alerts (minimum 3) are false positives produces a **tuning suggestion**. | `/analytics/summary`, Analytics page |

## 4. Real-world robustness

| # | Flaw | Consequence | Fix | Where |
|---|---|---|---|---|
| 14 | The design assumes a GPU and analyses every frame | It falls behind on a laptop or a college PC | Frames are **sampled** to a configurable fps (default 5) and resized to 640 px, using `yolo11n` (the smallest model). An **OpenCV HOG fallback** runs automatically if PyTorch is not installed. | `pipeline.py`, `detector.py` |
| 15 | Dwell time measured with the wall clock | On a slow CPU, a 30 s clip takes 60 s to process, which doubles every loiter time | Durations use **video time** (the frame timestamp), so they are correct however fast the hardware is. If processing falls more than 5 s behind, it jumps ahead to stay close to real time. | `_run()` |
| 16 | Recorded footage is judged by today's clock | A night-time intrusion clip reviewed at 11 a.m. looks like an allowed daytime entry | **"Clip recorded at"** time per uploaded video. Schedules and night scoring use the time the clip was recorded. | `Camera.simulate_time` |
| 17 | The system fails silently | Someone covers the camera or unplugs it and nobody knows. That is a common prelude to a real incident. | **Tamper detection** (the view stays nearly uniform for 5 s or more) and **signal-loss detection** (no frames for 10 s) create incidents themselves. Live feeds reconnect automatically. A camera health panel shows the state of every camera. | `pipeline.py` |
| 18 | Camera threads die on an exception | One bad stream takes down monitoring | Each camera runs in its own isolated worker. A crash marks only that camera as `error`. Cameras that were running resume when the server restarts. | `CameraWorker`, `lifespan` |

## 5. Privacy, security and law (DPDP Act 2023)

| # | Flaw | Risk | Fix | Where |
|---|---|---|---|---|
| 19 | Evidence snapshots show faces | Unnecessary processing of personal data, and footage of students can leak | **Faces are blurred in stored evidence** (head region of every detected person). Evidence shows *what happened*, not *who*. Admins can switch this off. | `draw_overlay(blur_people=True)` |
| 20 | Everyone sees everything | Management staff browse footage | **Role-based access**. *Admin*: cameras, zones, users, settings. *Operator*: watch feeds and review alerts. *Viewer*: alerts and statistics, **never footage**, enforced on the server. | `security.py`, `_redact()` |
| 21 | No record of who watched what | Misuse cannot be detected | An **audit log** records sign-ins (including failed ones), live views, opened incidents, reviews, and every zone, camera, user and settings change | `AuditLog` |
| 22 | Footage is kept forever | Breaches the storage-limitation principle | **Retention policy** (default 30 days). Older incidents and evidence are purged automatically every 6 hours, and the purge itself is audited. | `purge_expired()` |
| 23 | RTSP URLs contain camera passwords | Credentials leak to every browser | Credentials are **masked** in every API response | `serializers.py` |
| 24 | Face recognition is tempting to add | High legal risk, bias, and student backlash | **Deliberately excluded.** The system tracks anonymous, temporary IDs only. | Design decision |

## 6. Over-claiming

| # | Flaw | Fix |
|---|---|---|
| 25 | Claiming that YOLO person detection can detect *fights* | Fight detection is **not claimed**. It needs pose estimation plus a temporal action model trained on data such as RWF-2000, and it is on the roadmap. The product does flag *unusual gatherings*, an honest proxy signal that a human verifies. |
| 26 | Ultralytics is AGPL-3.0 | Fine for this prototype and for an internal pilot. A closed-source commercial product needs an Ultralytics Enterprise licence **or** a swap to a permissively licensed detector (e.g. RT-DETR from another source, YOLOX under Apache-2.0). The detector sits behind one interface (`make_tracker()`), so a swap touches only `detector.py`. |

## Limitations this build does not solve

- **It cannot tell an authorised person from an intruder inside an access window.** The next step is to integrate the college's RFID/biometric door logs, so an entry with no matching badge swipe raises the score.
- **Accuracy depends on camera placement.** Top-down fisheye views and very low light reduce detection. The pilot should start with 3–5 well-placed cameras.
- **Evidence is a frame sequence, not a video clip.** This keeps it light and browser-compatible. The original footage stays on the college NVR.
- **No access-control, PA-system or SMS integration yet.** The WebSocket event stream is the integration point.
