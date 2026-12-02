from pathlib import Path
import os

ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("MULE_DATA_DIR", ROOT_DIR / "data"))
RAW_DIR = DATA_DIR / "raw" / "sample"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
DEMO_DIR = SYNTHETIC_DIR / "demo"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
APP_NAME = "MULE SHERLOCK API"
APP_VERSION = "0.1.0"

UPLOAD_DIR = DATA_DIR / "uploads"
MAX_UPLOAD_BYTES = int(os.getenv("MULE_MAX_UPLOAD_BYTES", 25 * 1024 * 1024))


def db_path() -> Path:
    """SQLite file for investigation cases. Read at call time so tests can override it."""
    return Path(os.getenv("MULE_DB_PATH", DATA_DIR / "mule_sherlock.db"))


def model_dir() -> Path:
    """Directory holding the trained model bundle. Read at call time so tests can override it."""
    return Path(os.getenv("MULE_MODEL_DIR", ROOT_DIR / "backend" / "models" / "current"))
