from pathlib import Path
import os

ROOT_DIR = Path(__file__).resolve().parents[3]
DATA_DIR = Path(os.getenv("MULE_DATA_DIR", ROOT_DIR / "data"))
RAW_DIR = DATA_DIR / "raw" / "sample"
SYNTHETIC_DIR = DATA_DIR / "synthetic"
CORS_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]
APP_NAME = "MULE SHERLOCK API"
APP_VERSION = "0.1.0"
