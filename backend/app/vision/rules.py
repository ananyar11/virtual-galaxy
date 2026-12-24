"""Context-aware rule engine.

Pure Python (no OpenCV / YOLO imports) so it is fully unit-testable.  It receives tracked objects
(people, vehicles, bags) per processed frame and decides which *events* deserve a human's attention.

Design choices that address the weaknesses of a naive "YOLO + if-statement" system:
  * Foot point, not box centre, decides zone membership (a person standing *in front* of a door is
    not inside the room just because their head overlaps it).
  * N-frame confirmation + confidence threshold before anything fires (kills one-frame ghosts).
  * Grace period + spatial re-association: when ByteTrack loses an object for a moment and gives it
    a new ID, dwell time is inherited instead of silently restarting (loitering would never fire).
  * Context (zone policy, schedule, time of night, head count, detection confidence) produces a
    0-100 score, a severity, and plain-language reasons - never a bare "wrong activity" label.
  * Each track alerts once per zone per rule; crowding and running must be sustained.
  * Running speed is measured in *body heights per second*, so one threshold works whether the
    person is near the camera or far from it.
"""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, time

DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# COCO classes the pretrained YOLO model already knows - no extra dataset needed.
PERSON = "person"
VEHICLES = {"bicycle", "car", "motorcycle", "bus", "truck"}
BAGS = {"backpack", "handbag", "suitcase"}

BASE_SCORE = {"intrusion": 65, "after_hours": 60, "loitering": 40, "crowding": 45, "tamper": 70, "offline": 50,
              "vehicle_intrusion": 55, "unattended_object": 60, "running": 35}
TITLES = {
    "intrusion": "Unauthorised entry into restricted zone",
    "after_hours": "Presence in zone outside permitted hours",
    "loitering": "Prolonged presence (loitering) in sensitive zone",
    "crowding": "Unusual gathering in zone",
    "tamper": "Camera view blocked or tampered",
    "offline": "Camera feed lost",
    "vehicle_intrusion": "Vehicle in no-vehicle zone",
    "unattended_object": "Unattended object left in zone",
    "running": "Running in no-running zone",
}
CROWD_SUSTAIN_SECONDS = 2.0
REASSOCIATE_DISTANCE = 0.12  # normalised image units
OWNER_DISTANCE = 0.15  # a person this close (in image heights) is "with" the bag
OBJECT_MOVE_TOLERANCE = 0.04  # a bag that moves more than this is being carried, not left
RUN_CONFIRM_FRAMES = 3


# ---------------- geometry ----------------
def point_in_polygon(x: float, y: float, poly: list[list[float]]) -> bool:
    inside = False
    n = len(poly)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def foot_point(bbox: tuple[float, float, float, float]) -> tuple[float, float]:
    x1, _, x2, y2 = bbox
    return (x1 + x2) / 2.0, y2


# ---------------- schedule ----------------
def _hm(s: str) -> time:
    h, m = s.split(":")
    return time(int(h), int(m))


def within_schedule(schedule: list[dict], now: datetime) -> bool:
    """True if `now` falls in any allowed window. Supports overnight windows (22:00-06:00)."""
    t, day = now.time(), now.weekday()
    for w in schedule:
        start, end, days = _hm(w["start"]), _hm(w["end"]), w.get("days", list(range(7)))
        if start <= end:
            if day in days and start <= t < end:
                return True
        else:  # overnight: belongs to the day it started
            if (day in days and t >= start) or (((day - 1) % 7) in days and t < end):
                return True
    return False


def describe_schedule(schedule: list[dict]) -> str:
    if not schedule:
        return "no access permitted at any time"
    parts = []
    for w in schedule:
        days = w.get("days", list(range(7)))
        d = "daily" if len(days) == 7 else ",".join(DAY_NAMES[i] for i in sorted(days))
        parts.append(f"{d} {w['start']}-{w['end']}")
    return "access allowed " + "; ".join(parts)


def is_night(now: datetime) -> bool:
    return now.hour >= 22 or now.hour < 5


# ---------------- scoring ----------------
def severity_for(score: int) -> str:
    if score >= 85:
        return "critical"
    if score >= 65:
        return "high"
    if score >= 45:
        return "medium"
    return "low"


def score_event(rule: str, mods: list[tuple[int, str]]) -> tuple[int, str, list[str]]:
    score = BASE_SCORE[rule] + sum(m for m, _ in mods)
    score = max(0, min(100, int(round(score))))
    return score, severity_for(score), [r for _, r in mods if r]


# ---------------- data types ----------------
@dataclass
class Track:
    id: int
    bbox: tuple[float, float, float, float]  # normalised x1, y1, x2, y2
    conf: float
    cls: str = PERSON


@dataclass
class ZoneRule:
    id: int
    name: str
    polygon: list[list[float]]
    restricted: bool = False
    schedule: list[dict] = field(default_factory=list)
    loiter_seconds: int | None = None
    crowd_limit: int | None = None
    sensitivity: str = "medium"
    active: bool = True
    vehicles_prohibited: bool = False
    unattended_seconds: int | None = None
    running_limit: float | None = None  # body heights per second (walking ~0.8, running ~2+)


@dataclass
class Event:
    rule: str
    zone_id: int | None
    zone_name: str | None
    track_ids: list[int]
    person_count: int
    confidence: float
    score: int
    severity: str
    title: str
    reasons: list[str]


@dataclass
class _Member:
    tid: int
    enter_t: float
    last_t: float
    pt: tuple[float, float]
    cls: str = PERSON
    hits: int = 0
    conf_sum: float = 0.0
    alerted: set = field(default_factory=set)
    inherited_from: int | None = None
    fast_hits: int = 0
    anchor: tuple[float, float] | None = None  # where a bag was put down
    still_since: float | None = None
    alone_since: float | None = None

    @property
    def conf(self) -> float:
        return self.conf_sum / self.hits if self.hits else 0.0


@dataclass
class _ZoneState:
    members: dict[int, _Member] = field(default_factory=dict)  # people
    vehicles: dict[int, _Member] = field(default_factory=dict)
    objects: dict[int, _Member] = field(default_factory=dict)  # bags
    crowd_since: float | None = None
    crowd_alerted: bool = False


SENSITIVITY = {"low": (+2, -10, "Zone sensitivity set to low"), "medium": (0, 0, ""), "high": (-1, +10, "Zone marked high-sensitivity")}


class RuleEngine:
    def __init__(self, zones: list[ZoneRule], confirm_frames: int = 3, grace_seconds: float = 3.0,
                 min_confidence: float = 0.45, aspect: float = 16 / 9):
        self.confirm_frames = confirm_frames
        self.grace = grace_seconds
        self.min_conf = min_confidence
        self.aspect = aspect  # frame width / height, to measure distances in true proportions
        self.zones: list[ZoneRule] = []
        self.state: dict[int, _ZoneState] = {}
        self.history: dict[int, deque] = {}  # person tid -> (t, x, y, height) for speed
        self.set_zones(zones)

    def set_zones(self, zones: list[ZoneRule]) -> None:
        self.zones = [z for z in zones if z.active and len(z.polygon) >= 3]
        keep = {z.id for z in self.zones}
        self.state = {zid: st for zid, st in self.state.items() if zid in keep}
        for z in self.zones:
            self.state.setdefault(z.id, _ZoneState())

    def _dist(self, a, b) -> float:
        return math.hypot((a[0] - b[0]) * self.aspect, a[1] - b[1])

    # ---------------------------------------------------------------
    def update(self, tracks: list[Track], t: float, now: datetime) -> list[Event]:
        events: list[Event] = []
        obj_conf = max(0.25, self.min_conf - 0.15)  # bags/vehicles score lower in COCO models
        people = [tr for tr in tracks if tr.cls == PERSON and tr.conf >= self.min_conf]
        vehicles = [tr for tr in tracks if tr.cls in VEHICLES and tr.conf >= obj_conf]
        bags = [tr for tr in tracks if tr.cls in BAGS and tr.conf >= obj_conf]
        self._update_history(people, t)
        for zone in self.zones:
            st = self.state[zone.id]
            need = max(1, self.confirm_frames + SENSITIVITY[zone.sensitivity][0])
            self._update_membership(zone, st.members, people, t, self.grace)
            present = [m for m in st.members.values() if m.last_t == t and m.hits >= need]
            events += self._check_access(zone, present, now)
            events += self._check_loitering(zone, present, t, now)
            events += self._check_crowding(zone, st, present, t, now)
            events += self._check_running(zone, present, t, now)
            if zone.vehicles_prohibited:
                self._update_membership(zone, st.vehicles, vehicles, t, self.grace)
                events += self._check_vehicles(zone, st, t, need, now)
            if zone.unattended_seconds:
                # bags flicker in and out of detection far more than people: longer grace
                self._update_membership(zone, st.objects, bags, t, self.grace * 3)
                events += self._check_unattended(zone, st, people, t, now)
        return events

    def _update_history(self, people: list[Track], t: float) -> None:
        for tr in people:
            fx, fy = foot_point(tr.bbox)
            self.history.setdefault(tr.id, deque(maxlen=15)).append((t, fx, fy, tr.bbox[3] - tr.bbox[1]))
        for tid in [tid for tid, h in self.history.items() if t - h[-1][0] > 5]:
            del self.history[tid]

    def speed(self, tid: int, t: float) -> float | None:
        """Body heights per second over the last ~1 s, or None if not enough data."""
        pts = [p for p in self.history.get(tid, ()) if t - p[0] <= 1.2]
        if len(pts) < 3 or pts[-1][0] - pts[0][0] < 0.5:
            return None
        (t0, x0, y0, _), (t1, x1, y1, _) = pts[0], pts[-1]
        height = sum(p[3] for p in pts) / len(pts)
        if height <= 0.02:
            return None
        return self._dist((x0, y0), (x1, y1)) / (t1 - t0) / height

    def _update_membership(self, zone: ZoneRule, members: dict[int, _Member], tracks: list[Track], t: float,
                           grace: float) -> None:
        inside = {}
        for tr in tracks:
            fx, fy = foot_point(tr.bbox)
            if point_in_polygon(fx, fy, zone.polygon):
                inside[tr.id] = (tr, (fx, fy))
        for tid, (tr, pt) in inside.items():
            m = members.get(tid)
            if m is None:
                m = self._reassociate(members, pt, t, grace, exclude=set(inside))
                if m is not None:
                    members.pop(m.tid, None)
                    m.inherited_from, m.tid = m.tid, tid
                else:
                    m = _Member(tid=tid, enter_t=t, last_t=t, pt=pt, cls=tr.cls)
                members[tid] = m
            m.hits += 1
            m.conf_sum += tr.conf
            m.last_t, m.pt, m.cls = t, pt, tr.cls
        for tid in [tid for tid, m in members.items() if t - m.last_t > grace]:
            del members[tid]

    def _reassociate(self, members, pt, t: float, grace: float, exclude: set) -> _Member | None:
        best, best_d = None, REASSOCIATE_DISTANCE
        for m in members.values():
            if m.tid in exclude or m.last_t >= t or t - m.last_t > grace:
                continue
            d = self._dist(m.pt, pt)
            if d < best_d:
                best, best_d = m, d
        return best

    # ---------------------------------------------------------------
    def _common_mods(self, zone: ZoneRule, members: list[_Member], now: datetime, noun: str = "people"):
        mods: list[tuple[int, str]] = []
        if is_night(now):
            mods.append((15, f"Occurred at night ({now:%H:%M})"))
        if len(members) > 1:
            mods.append((min(15, 5 * (len(members) - 1)), f"{len(members)} {noun} involved"))
        _, smod, sreason = SENSITIVITY[zone.sensitivity]
        if smod:
            mods.append((smod, sreason))
        conf = sum(m.conf for m in members) / len(members) if members else 0
        if members and conf < 0.6:
            mods.append((-10, f"Low detection confidence ({conf:.2f}) - verify footage"))
        return mods

    def _event(self, rule, zone, members, now, extra_mods, noun="people") -> Event:
        mods = extra_mods + self._common_mods(zone, members, now, noun)
        score, sev, reasons = score_event(rule, mods)
        conf = sum(m.conf for m in members) / len(members) if members else 0.0
        return Event(rule=rule, zone_id=zone.id, zone_name=zone.name, track_ids=[m.tid for m in members],
                     person_count=len(members), confidence=round(conf, 3), score=score, severity=sev,
                     title=f"{TITLES[rule]}: {zone.name}", reasons=reasons)

    def _check_access(self, zone: ZoneRule, present: list[_Member], now: datetime) -> list[Event]:
        if not zone.restricted or not present or within_schedule(zone.schedule, now):
            return []
        rule = "after_hours" if zone.schedule else "intrusion"
        fresh = [m for m in present if rule not in m.alerted]
        if not fresh:
            return []
        for m in fresh:
            m.alerted.add(rule)
        reason = (f"Entered restricted zone '{zone.name}' at {DAY_NAMES[now.weekday()]} {now:%H:%M}; "
                  f"{describe_schedule(zone.schedule)}")
        return [self._event(rule, zone, fresh, now, [(0, reason)])]

    def _check_loitering(self, zone, present, t, now) -> list[Event]:
        if not zone.loiter_seconds:
            return []
        out = []
        for m in present:
            dwell = t - m.enter_t
            if dwell >= zone.loiter_seconds and "loitering" not in m.alerted:
                m.alerted.add("loitering")
                over = min(20, int((dwell / zone.loiter_seconds - 1) * 20))
                mods = [(0, f"Stayed {int(dwell)}s in '{zone.name}' (limit {zone.loiter_seconds}s)")]
                if over:
                    mods.append((over, ""))
                if zone.restricted:
                    mods.append((10, "Zone is restricted"))
                if m.inherited_from is not None:
                    mods.append((0, "Tracking briefly lost and re-acquired; dwell time carried over"))
                out.append(self._event("loitering", zone, [m], now, mods))
        return out

    def _check_crowding(self, zone, st: _ZoneState, present, t, now) -> list[Event]:
        if not zone.crowd_limit:
            return []
        if len(present) <= zone.crowd_limit:
            st.crowd_since, st.crowd_alerted = None, False
            return []
        if st.crowd_since is None:
            st.crowd_since = t
        if st.crowd_alerted or t - st.crowd_since < CROWD_SUSTAIN_SECONDS:
            return []
        st.crowd_alerted = True
        mods = [(0, f"{len(present)} people in '{zone.name}' (limit {zone.crowd_limit}) for "
                    f"{t - st.crowd_since:.0f}s+"),
                (min(20, 5 * (len(present) - zone.crowd_limit)), "")]
        return [self._event("crowding", zone, present, now, mods)]

    def _check_running(self, zone, present, t, now) -> list[Event]:
        if not zone.running_limit:
            return []
        out = []
        for m in present:
            sp = self.speed(m.tid, t)
            m.fast_hits = m.fast_hits + 1 if sp is not None and sp >= zone.running_limit else 0
            if m.fast_hits >= RUN_CONFIRM_FRAMES and "running" not in m.alerted:
                m.alerted.add("running")
                mods = [(0, f"Moving at {sp:.1f} body-heights/s in '{zone.name}' (limit {zone.running_limit:g}; "
                            f"walking is about 0.8)")]
                if zone.restricted:
                    mods.append((10, "Zone is restricted"))
                if sp >= zone.running_limit * 1.5:
                    mods.append((10, "Sprinting speed"))
                out.append(self._event("running", zone, [m], now, mods))
        return out

    def _check_vehicles(self, zone, st: _ZoneState, t, need, now) -> list[Event]:
        fresh = [m for m in st.vehicles.values()
                 if m.last_t == t and m.hits >= need and "vehicle_intrusion" not in m.alerted]
        if not fresh:
            return []
        for m in fresh:
            m.alerted.add("vehicle_intrusion")
        kinds = ", ".join(sorted({m.cls for m in fresh}))
        mods = [(0, f"{kinds.capitalize()} detected inside pedestrian-only zone '{zone.name}'")]
        if zone.restricted and not within_schedule(zone.schedule, now):
            mods.append((10, "Zone is restricted at this time"))
        return [self._event("vehicle_intrusion", zone, fresh, now, mods, noun="vehicles")]

    def _check_unattended(self, zone, st: _ZoneState, people: list[Track], t, now) -> list[Event]:
        out = []
        feet = [foot_point(p.bbox) for p in people]
        for m in st.objects.values():
            if m.anchor is None or self._dist(m.anchor, m.pt) > OBJECT_MOVE_TOLERANCE:
                m.anchor, m.still_since, m.alone_since = m.pt, t, None  # being carried / just put down
                m.alerted.discard("unattended_object")
                continue
            owner_near = any(self._dist(f, m.pt) <= OWNER_DISTANCE for f in feet)
            if owner_near:
                m.alone_since = None
                continue
            if m.alone_since is None:
                m.alone_since = t
            alone = t - m.alone_since
            if alone >= zone.unattended_seconds and "unattended_object" not in m.alerted:
                m.alerted.add("unattended_object")
                mods = [(0, f"{m.cls.capitalize()} stationary for {int(t - m.still_since)}s in '{zone.name}' with "
                            f"nobody within reach for {int(alone)}s (limit {zone.unattended_seconds}s)")]
                if zone.restricted:
                    mods.append((10, "Zone is restricted"))
                out.append(self._event("unattended_object", zone, [m], now, mods, noun="objects"))
        return out


def camera_event(rule: str, reason: str, now: datetime) -> Event:
    mods = [(0, reason)]
    if is_night(now):
        mods.append((15, f"Occurred at night ({now:%H:%M})"))
    score, sev, reasons = score_event(rule, mods)
    return Event(rule=rule, zone_id=None, zone_name=None, track_ids=[], person_count=0, confidence=1.0,
                 score=score, severity=sev, title=TITLES[rule], reasons=reasons)
