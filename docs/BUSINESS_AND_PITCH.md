# CampusGuard AI: business case and sales pitch

## 1. Market (India)

| Indicator | Figure | Source (as cited in our research notes: verify before presenting) |
|---|---|---|
| India video surveillance market, 2025 | ~US$4.4 B | Mordor Intelligence, *India Video Surveillance Market* |
| Projection, 2031 | ~US$7.8 B (≈9.9% CAGR) | Mordor Intelligence |
| Alternative estimate | US$5.6 B (2025) → US$12.1 B (2033) | Pheonix Research |

These figures cover *all* video surveillance: cameras, recorders and installation. The two reports use different definitions, so we quote them separately and do not add them together. Our segment is the **analytics software layer on top of cameras that are already installed**. It is smaller, but it grows faster, because institutions can make existing cameras smarter instead of replacing them.

**Why now**
- Colleges and factories already run 50–200 cameras each, and almost nobody watches them live.
- A guard watching 16 feeds misses most events. Today CCTV is used *after* an incident, not to prevent one.
- Inference on a CPU is now cheap enough to run on a college's existing PC or a ₹40–60k mini-PC, with no GPU server.
- India's DPDP Act 2023 pushes institutions towards *documented, purpose-limited* monitoring. Our audit log, retention policy and blurred evidence are a selling point, not an extra cost.

## 2. Customers

| Segment | Pain | Entry use case |
|---|---|---|
| **Private engineering colleges** (initial target) | Labs with costly equipment, hostels, after-hours access | Lab after-hours, hostel gate loitering, exam-corridor gathering |
| Universities | Large campuses with few guards | Perimeter and restricted buildings |
| Schools | Child safety and entry control | Gate intrusion during class hours |
| Industrial campuses | Restricted production and hazard zones | No-entry zones near machinery, night intrusion |
| Hospitals, corporate parks | Restricted departments | Server rooms, pharmacy stores |

**Who buys:** principal or management (budget), chief security officer (user), IT head (installation). **Who influences:** the parents' association and NAAC/NBA safety audit requirements.

## 3. Competitors and positioning

| Competitor | Strength | Where CampusGuard differs |
|---|---|---|
| Videonetics (India) | Full VMS and analytics, government and city-scale projects | Enterprise-priced, built for large integrations; we are campus-first and self-serve |
| Staqu JARVIS | Strong AI catalogue (violence, crowd, intrusion) | Broad, horizontal platform; we focus on campus policies and review workflow |
| CP PLUS | Huge camera install base, built-in analytics | Analytics tied to their own hardware; we work with any brand over RTSP |
| Enalytix | CCTV-to-alerts startup across industries | Horizontal; less tailored to education |
| Matrix Comsec | Access control + VMS | Can be a *partner*: their door logs make our alerts more accurate |

**Positioning:** *the affordable, privacy-first campus-safety layer for the cameras you already own.* Its differentiators still have to be proven in a pilot:
1. Rules written in campus language (labs, hostels, timetables), not "line-crossing analytics".
2. Every alert explains itself and is reviewed by a person. Precision is measured on *your* campus.
3. Privacy built in: blurred evidence, no face recognition, retention limits, audit trail.
4. Runs on a CPU, so no GPU purchase and no footage sent to the cloud.

We do **not** claim better AI than the established players. We claim a better fit and lower adoption cost for mid-sized institutions.

## 4. Business model (B2B)

| Revenue line | Basis |
|---|---|
| Setup fee (one-time) | Camera survey, zone and policy workshop, installation, staff training |
| Annual subscription | Per *analysed* camera (not per installed camera), in tiers of 10 / 25 / 50 |
| Hardware (optional, at cost plus a margin) | Edge mini-PC when the college has no spare machine |
| Add-on modules | Access-control integration, SMS/WhatsApp escalation, fight detection (roadmap) |

**Pricing method:** we do not quote prices before the pilot. Each tier will be priced from (a) hardware cost per camera at 5 fps on CPU, (b) support hours per month, and (c) competitor quotes collected during pilot conversations. It will be set *below the cost of one extra night guard per year*, which is the number a principal compares against.

**Go to market:** a free 30-day pilot on 3–5 cameras, then a paid expansion. Channels: local CCTV installers as resellers (they already hold the relationships), engineering college associations, and TPO/alumni networks.

## 5. Risks and mitigations

| Risk | Mitigation |
|---|---|
| False alarms erode trust | N-frame confirmation, scoring, human review, precision reported every week |
| Privacy objections from students | Signage, blurred evidence, no face ID, viewer role without footage, published retention policy |
| Poor camera angles or lighting | Pre-pilot camera survey; start with the 3–5 best views |
| AGPL licence of YOLO | Enterprise licence or an Apache-licensed detector before commercial launch (behind one interface) |
| Large incumbents | Stay narrow (campus-first), partner with installers and access-control vendors |

## 6. Sales pitch: St. Vincent Pallotti College of Engineering & Technology, Nagpur

**Why this organisation:** an established engineering college with laboratories, workshops, hostels and a large campus. It is the exact profile of our first segment, and it is local, so we can run a hands-on pilot and iterate weekly.

> **To the Principal and the Security In-charge:**
>
> Your campus already has CCTV. Today that footage is mostly checked *after* something has happened, because no one can watch dozens of screens at once.
>
> CampusGuard AI watches with your team. You tell it your rules in your own terms: *"No one in the Chemistry lab after 6 p.m."*, *"Nobody lingers at the girls' hostel gate for more than two minutes"*, *"Alert us if the exam corridor fills up"*. It runs on your existing cameras and on one PC on your network. No footage leaves campus.
>
> When something breaks a rule, your security desk gets an alert within seconds. The alert says what happened, where, and *why it was flagged*, with a short blurred image sequence as evidence. A guard decides what to do. The AI never decides, and it never identifies anyone by face.
>
> If someone covers or disconnects a camera, that is an alert too.
>
> We propose a **free 30-day pilot on 3–5 cameras** that you choose: one lab, one hostel gate, one corridor. At the end you get a report with how many alerts were raised, how many your team confirmed as real, how quickly they were handled, and what was missed. You decide on expansion based on *your* numbers, not our claims.

**Pilot success criteria (agreed up front):** confirmed-alert precision ≥ 70% after week 2 tuning, median acknowledgement under 2 minutes, zero footage leaving campus, and security staff satisfaction ≥ 4/5.
