from pathlib import Path
import os
from dotenv import load_dotenv

# Load backend/.env
BACKEND_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND_DIR / ".env")

# backend/app/core/config.py -> repository root
ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = (
    Path(os.getenv("MULE_DATA_DIR") or str(ROOT_DIR / "data")).expanduser().resolve()
)
AMLSIM_DIR = DATA_DIR / "amlsim_10k"
RAW_DIR = DATA_DIR / "raw" / "sample"
SYNTHETIC_DIR = DATA_DIR / "synthetic"

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
CORS_ORIGINS = [
    x.strip()
    for x in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if x.strip()
]

APP_NAME = "MULE SHERLOCK API"
APP_VERSION = "1.1.0"
