from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AuditLog, User
from ..runtime import get_runtime, set_runtime
from ..schemas import SettingsOut, SettingsUpdate, TokenOut, UserCreate, UserOut, UserUpdate
from ..security import audit, create_token, current_user, hash_password, require, verify_password
from ..vision.pipeline import manager

router = APIRouter(prefix="/api", tags=["auth & admin"])


@router.post("/auth/login", response_model=TokenOut)
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == form.username).first()
    if not user or not user.active or not verify_password(form.password, user.password_hash):
        audit(db, None, "login_failed", form.username)
        raise HTTPException(401, "Incorrect username or password")
    audit(db, user, "login")
    return TokenOut(access_token=create_token(user), user=UserOut.model_validate(user))


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(require("admin"))):
    return db.query(User).order_by(User.id).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    if db.query(User).filter(User.username == body.username).first():
        raise HTTPException(409, "Username already exists")
    u = User(username=body.username, full_name=body.full_name, role=body.role,
             password_hash=hash_password(body.password))
    db.add(u)
    db.commit()
    audit(db, admin, "user_created", body.username, f"role={body.role}")
    return u


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "User not found")
    if u.id == admin.id and (body.role not in (None, "admin") or body.active is False):
        raise HTTPException(400, "You cannot demote or disable yourself")
    if body.role:
        u.role = body.role
    if body.active is not None:
        u.active = body.active
    if body.password:
        u.password_hash = hash_password(body.password)
    db.commit()
    audit(db, admin, "user_updated", u.username, body.model_dump_json(exclude={"password"}, exclude_none=True))
    return u


@router.get("/audit")
def audit_log(limit: int = 200, action: str | None = None, db: Session = Depends(get_db),
              _: User = Depends(require("admin"))):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    rows = q.order_by(AuditLog.id.desc()).limit(min(limit, 1000)).all()
    return [{"id": r.id, "username": r.username, "action": r.action, "target": r.target, "detail": r.detail,
             "created_at": r.created_at} for r in rows]


@router.get("/settings", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db), _: User = Depends(current_user)):
    return get_runtime(db)


@router.put("/settings", response_model=SettingsOut)
def write_settings(body: SettingsUpdate, db: Session = Depends(get_db), admin: User = Depends(require("admin"))):
    out = set_runtime(db, body.model_dump(exclude_none=True))
    audit(db, admin, "settings_changed", "", body.model_dump_json(exclude_none=True))
    for cid in list(manager.workers):
        manager.reload(cid)
    return out
