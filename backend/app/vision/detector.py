"""Person detection + tracking backends.

* YoloTracker  - Ultralytics YOLO (person class only) with ByteTrack. Default.
* HogTracker   - OpenCV HOG person detector + IoU tracker. Zero extra dependencies; used automatically
                 when ultralytics/torch is not installed so the product still runs on very weak hardware.
Both return normalised Track objects so the rule engine never cares which one ran.
"""
from __future__ import annotations

import logging

import cv2
import numpy as np

from ..config import settings
from .rules import BAGS, PERSON, VEHICLES, Track

# COCO ids: person, bicycle, car, motorcycle, bus, truck, backpack, handbag, suitcase
COCO_CLASSES = [0, 1, 2, 3, 5, 7, 24, 26, 28]

log = logging.getLogger("campusguard.detector")


class YoloTracker:
    name = "yolo+bytetrack"

    def __init__(self):
        from ultralytics import YOLO  # heavy import, deferred

        self.model = YOLO(settings.yolo_weights)
        self.names = self.model.names

    def __call__(self, frame: np.ndarray, min_conf: float) -> list[Track]:
        h, w = frame.shape[:2]
        res = self.model.track(frame, persist=True, tracker=settings.tracker_config, classes=COCO_CLASSES,
                               conf=max(0.1, min_conf - 0.25), imgsz=settings.infer_width, verbose=False)[0]
        boxes = res.boxes
        if boxes is None or boxes.id is None:
            return []
        out = []
        for xyxy, tid, conf, c in zip(boxes.xyxy.cpu().numpy(), boxes.id.cpu().numpy(), boxes.conf.cpu().numpy(),
                                      boxes.cls.cpu().numpy()):
            x1, y1, x2, y2 = xyxy
            name = self.names[int(c)]
            if name in VEHICLES or name in BAGS or name == PERSON:
                out.append(Track(int(tid), (x1 / w, y1 / h, x2 / w, y2 / h), float(conf), name))
        return out


def _iou(a, b) -> float:
    ix1, iy1, ix2, iy2 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


class HogTracker:
    name = "hog+iou (people only)"

    def __init__(self):
        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        self.tracks: dict[int, tuple] = {}
        self.missed: dict[int, int] = {}
        self.next_id = 1

    def __call__(self, frame: np.ndarray, min_conf: float) -> list[Track]:
        h, w = frame.shape[:2]
        rects, weights = self.hog.detectMultiScale(frame, winStride=(8, 8), padding=(8, 8), scale=1.05)
        dets = []
        for (x, y, bw, bh), wt in zip(rects, np.ravel(weights) if len(rects) else []):
            conf = float(1 / (1 + np.exp(-wt)))  # squash SVM margin into 0..1
            dets.append(((x / w, y / h, (x + bw) / w, (y + bh) / h), conf))
        out, used = [], set()
        for tid, box in list(self.tracks.items()):
            best, best_iou = None, 0.3
            for i, (db, _) in enumerate(dets):
                if i not in used and (v := _iou(box, db)) > best_iou:
                    best, best_iou = i, v
            if best is None:
                self.missed[tid] = self.missed.get(tid, 0) + 1
                if self.missed[tid] > 10:
                    self.tracks.pop(tid)
                    self.missed.pop(tid)
                continue
            used.add(best)
            self.tracks[tid], self.missed[tid] = dets[best][0], 0
            out.append(Track(tid, dets[best][0], dets[best][1]))
        for i, (db, conf) in enumerate(dets):
            if i not in used:
                tid = self.next_id
                self.next_id += 1
                self.tracks[tid], self.missed[tid] = db, 0
                out.append(Track(tid, db, conf))
        return out


def make_tracker():
    if settings.detector in ("auto", "yolo"):
        try:
            return YoloTracker()
        except Exception as exc:  # ultralytics missing or weights download failed
            if settings.detector == "yolo":
                raise
            log.warning("YOLO unavailable (%s); falling back to OpenCV HOG detector", exc)
    return HogTracker()
