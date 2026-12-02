from pathlib import Path
import os
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")
ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("MULE_DATA_DIR") or str(BACKEND_DIR / "data")).expanduser().resolve()
AMLSIM_DIR = DATA_DIR / "amlsim_10k"
RAW_DIR = DATA_DIR / "raw" / "sample"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
UPLOAD_DIR = Path(os.getenv("MULE_UPLOAD_DIR") or str(DATA_DIR / "uploads")).expanduser().resolve()
DB_PATH = Path(os.getenv("MULE_DB_PATH") or str(DATA_DIR / "mule_sherlock.db")).expanduser().resolve()
DATASET_STATE_PATH = DATA_DIR / ".active_dataset"
MAX_UPLOAD_BYTES = int(os.getenv("MULE_MAX_UPLOAD_BYTES") or os.getenv("MAX_UPLOAD_BYTES") or str(25 * 1024 * 1024))
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
CORS_ORIGINS = [x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000,http://localhost:3001,http://127.0.0.1:3001").split(",") if x.strip()]
APP_NAME = "MULE SHERLOCK API"
APP_VERSION = "1.2.0"


def db_path() -> Path:
    """SQLite file for investigation cases. Read at call time so tests can override it."""
    return Path(os.getenv("MULE_DB_PATH") or str(DB_PATH)).expanduser().resolve()


def model_dir() -> Path:
    """Directory holding the trained model bundle. Read at call time so tests can override it."""
    return Path(os.getenv("MULE_MODEL_DIR", ROOT_DIR / "backend" / "models" / "current"))
