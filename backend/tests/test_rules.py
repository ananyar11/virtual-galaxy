from datetime import datetime

from app.vision.rules import RuleEngine, Track, ZoneRule, point_in_polygon, within_schedule

SQUARE = [[0.5, 0.5], [1.0, 0.5], [1.0, 1.0], [0.5, 1.0]]  # bottom-right quarter
WED_NIGHT = datetime(2026, 12, 23, 23, 10)  # Wednesday 23:10
WED_DAY = datetime(2026, 12, 23, 11, 0)


def inside(tid, conf=0.9):  # foot point (0.75, 0.9) is inside SQUARE
    return Track(tid, (0.7, 0.6, 0.8, 0.9), conf)


def outside(tid, conf=0.9):  # foot point (0.25, 0.4) outside
    return Track(tid, (0.2, 0.1, 0.3, 0.4), conf)


def run(engine, frames, now, dt=0.2, t0=0.0):
    events = []
    for i, tracks in enumerate(frames):
        events += engine.update(tracks, t0 + i * dt, now)
    return events


def test_point_in_polygon():
    assert point_in_polygon(0.75, 0.75, SQUARE)
    assert not point_in_polygon(0.25, 0.75, SQUARE)


def test_schedule_and_overnight_windows():
    office = [{"days": [0, 1, 2, 3, 4], "start": "08:00", "end": "18:00"}]
    assert within_schedule(office, WED_DAY)
    assert not within_schedule(office, WED_NIGHT)
    night_shift = [{"days": [2], "start": "22:00", "end": "06:00"}]
    assert within_schedule(night_shift, WED_NIGHT)
    assert within_schedule(night_shift, datetime(2026, 12, 24, 3, 0))  # Thursday early morning
    assert not within_schedule(night_shift, datetime(2026, 12, 25, 3, 0))


def test_intrusion_needs_confirmation_frames():
    eng = RuleEngine([ZoneRule(1, "Server room", SQUARE, restricted=True)], confirm_frames=3)
    assert run(eng, [[inside(1)]] * 2, WED_DAY) == []  # 2 frames: could be a glitch
    ev = eng.update([inside(1)], 0.6, WED_DAY)
    assert len(ev) == 1 and ev[0].rule == "intrusion"
    assert eng.update([inside(1)], 0.8, WED_DAY) == []  # same person does not alert twice


def test_foot_point_not_centre():
    # doorway zone in the upper half; a person standing in front of it has their box centre (y=0.45)
    # inside the zone but their feet (y=0.7) on the corridor floor - they have not entered
    doorway = [[0.5, 0.0], [1.0, 0.0], [1.0, 0.5], [0.5, 0.5]]
    eng = RuleEngine([ZoneRule(1, "Lab door", doorway, restricted=True)], confirm_frames=1)
    assert eng.update([Track(1, (0.6, 0.2, 0.7, 0.7), 0.9)], 0, WED_DAY) == []
    assert len(eng.update([Track(1, (0.6, 0.0, 0.7, 0.4), 0.9)], 0.2, WED_DAY)) == 1


def test_low_confidence_ignored():
    eng = RuleEngine([ZoneRule(1, "Lab", SQUARE, restricted=True)], confirm_frames=1, min_confidence=0.5)
    assert eng.update([inside(1, conf=0.3)], 0, WED_DAY) == []


def test_schedule_makes_entry_allowed_or_after_hours():
    zone = ZoneRule(1, "Chem lab", SQUARE, restricted=True,
                    schedule=[{"days": [0, 1, 2, 3, 4], "start": "08:00", "end": "18:00"}])
    assert run(RuleEngine([zone], confirm_frames=1), [[inside(1)]] * 5, WED_DAY) == []
    ev = run(RuleEngine([zone], confirm_frames=1), [[inside(1)]] * 5, WED_NIGHT)
    assert [e.rule for e in ev] == ["after_hours"]
    assert ev[0].severity in ("high", "critical")  # night time raises the score
    assert any("night" in r for r in ev[0].reasons)


def test_loitering_survives_id_switch():
    zone = ZoneRule(1, "Hostel gate", SQUARE, loiter_seconds=10)
    eng = RuleEngine([zone], confirm_frames=1, grace_seconds=3)
    frames = [[inside(7)]] * 30 + [[]] * 5 + [[inside(8)]] * 30  # 6s, 1s occlusion, new ID for 6s
    ev = run(eng, frames, WED_DAY)
    assert len(ev) == 1 and ev[0].rule == "loitering"
    assert ev[0].track_ids == [8]
    assert any("carried over" in r for r in ev[0].reasons)


def test_loitering_resets_after_real_exit():
    eng = RuleEngine([ZoneRule(1, "Gate", SQUARE, loiter_seconds=10)], confirm_frames=1, grace_seconds=3)
    frames = [[inside(1)]] * 30 + [[outside(1)]] * 25 + [[inside(1)]] * 30  # leaves for 5s > grace
    assert run(eng, frames, WED_DAY) == []


def test_crowding_must_be_sustained():
    eng = RuleEngine([ZoneRule(1, "Corridor", SQUARE, crowd_limit=2)], confirm_frames=1)
    crowd = [inside(i) for i in range(1, 6)]
    assert run(eng, [crowd] * 5, WED_DAY) == []  # 0.8s spike
    ev = run(eng, [crowd] * 15, WED_DAY, t0=1.0)
    assert len(ev) == 1 and ev[0].rule == "crowding" and ev[0].person_count == 5


def test_unrestricted_zone_without_rules_is_silent():
    eng = RuleEngine([ZoneRule(1, "Canteen", SQUARE)], confirm_frames=1)
    assert run(eng, [[inside(1), inside(2)]] * 50, WED_NIGHT) == []


# ---------------- object classes the pretrained COCO model already knows ----------------
def car(tid, x=0.75):
    return Track(tid, (x - 0.1, 0.6, x + 0.1, 0.9), 0.8, "car")


def bag(tid, x=0.75, cls="backpack"):
    return Track(tid, (x - 0.02, 0.85, x + 0.02, 0.9), 0.5, cls)


def test_vehicle_in_pedestrian_zone():
    eng = RuleEngine([ZoneRule(1, "Walkway", SQUARE, vehicles_prohibited=True)], confirm_frames=3)
    ev = run(eng, [[car(5), inside(1)]] * 5, WED_DAY)
    assert [e.rule for e in ev] == ["vehicle_intrusion"]
    assert ev[0].track_ids == [5] and "Car" in ev[0].reasons[0]


def test_vehicle_ignored_where_allowed():
    eng = RuleEngine([ZoneRule(1, "Parking", SQUARE, loiter_seconds=600)], confirm_frames=1)
    assert run(eng, [[car(5)]] * 20, WED_DAY) == []


def test_unattended_bag_needs_owner_absent():
    eng = RuleEngine([ZoneRule(1, "Library", SQUARE, unattended_seconds=10)], confirm_frames=1)
    owner = Track(1, (0.72, 0.6, 0.82, 0.9), 0.9)  # standing right next to the bag
    assert run(eng, [[bag(9), owner]] * 75, WED_DAY) == []  # 15 s, but owner present
    ev = run(eng, [[bag(9)]] * 60, WED_DAY, t0=15.0)  # owner walks away for 12 s
    assert [e.rule for e in ev] == ["unattended_object"]
    assert "Backpack" in ev[0].reasons[0]


def test_carried_bag_is_not_unattended():
    eng = RuleEngine([ZoneRule(1, "Lobby", SQUARE, unattended_seconds=5)], confirm_frames=1)
    frames = [[bag(9, x=0.55 + 0.4 * i / 60)] for i in range(60)]  # bag moving across zone, no person
    assert run(eng, frames, WED_DAY) == []


def walker(tid, i, speed_bh, dt=0.2, aspect=1.0):
    """Distant person 0.06 tall moving right at `speed_bh` body-heights/s."""
    x = 0.55 + speed_bh * 0.06 * dt * i / aspect
    return Track(tid, (x - 0.01, 0.84, x + 0.01, 0.9), 0.9)


def test_running_detected_walking_ignored():
    zone = ZoneRule(1, "Corridor", SQUARE, running_limit=2.0)
    walk = RuleEngine([zone], confirm_frames=1, aspect=1.0)
    assert run(walk, [[walker(1, i, 0.8)] for i in range(10)], WED_DAY) == []
    sprint = RuleEngine([zone], confirm_frames=1, aspect=1.0)
    ev = run(sprint, [[walker(1, i, 3.5)] for i in range(10)], WED_DAY)
    assert [e.rule for e in ev] == ["running"]
    assert any("Sprinting" in r for r in ev[0].reasons)
