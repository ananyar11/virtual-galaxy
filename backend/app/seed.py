"""First-run bootstrap: default accounts so the dashboard is usable immediately.

Change these passwords (Users page) before any real deployment.
"""
import logging

from .database import SessionLocal
from .models import User
from .security import hash_password

log = logging.getLogger("campusguard.seed")

DEFAULT_USERS = [
    ("admin", "Campus Admin", "admin", "admin@123"),
    ("operator", "Security Desk", "operator", "operator@123"),
    ("viewer", "Principal's Office", "viewer", "viewer@123"),
]


def seed():
    with SessionLocal() as db:
        if db.query(User).count():
            return
        for username, name, role, pw in DEFAULT_USERS:
            db.add(User(username=username, full_name=name, role=role, password_hash=hash_password(pw)))
        db.commit()
        log.warning("Created default users admin/operator/viewer - change their passwords.")
