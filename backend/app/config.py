"""Central configuration. Every value can be overridden with an env var or backend/.env."""
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", env_prefix="CG_", extra="ignore")

    # Database: PostgreSQL in production (docker-compose), SQLite fallback so a laptop demo needs nothing installed.
    database_url: str = f"sqlite:///{(BASE_DIR / 'campusguard.db').as_posix()}"

    # Auth
    jwt_secret: str = "change-me-in-production-use-a-long-random-string"
    jwt_expire_minutes: int = 12 * 60

    # Storage
    storage_dir: Path = BASE_DIR / "storage"

    # Vision
    detector: str = "auto"  # auto | yolo | hog
    yolo_weights: str = "yolo11n.pt"
    tracker_config: str = "bytetrack.yaml"
    infer_width: int = 640  # frames are resized before inference (CPU friendly)
    default_process_fps: float = 5.0  # frame sampling: we never need 25 fps to detect intrusion
    min_confidence: float = 0.45

    # Rule engine anti-false-positive knobs
    confirm_frames: int = 3  # a person must be inside a zone for N processed frames before an event fires
    grace_seconds: float = 3.0  # brief occlusion / ID switch does not reset dwell time
    incident_merge_seconds: float = 60.0  # repeated alerts for same zone+rule merge into one incident

    # Camera health
    tamper_std_threshold: float = 12.0  # near-uniform frame (lens covered / sprayed / pointed at wall)
    tamper_seconds: float = 5.0

    # Privacy
    blur_people_in_evidence: bool = True
    retention_days: int = 30

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


settings = Settings()
settings.storage_dir.mkdir(parents=True, exist_ok=True)
(settings.storage_dir / "uploads").mkdir(exist_ok=True)
(settings.storage_dir / "evidence").mkdir(exist_ok=True)
