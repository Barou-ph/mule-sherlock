from pathlib import Path
import os
import shutil
import sys

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"

# Cho phép import app.main và các module trong backend
sys.path.insert(0, str(BACKEND_DIR))

if os.getenv("VERCEL"):
    os.environ.setdefault("MULE_DATA_DIR", str(ROOT_DIR / "data"))

    # SQLite được copy sang vùng tạm có quyền ghi của Vercel
    source_db = ROOT_DIR / "data" / "mule_sherlock.db"
    target_db = Path("/tmp/mule_sherlock.db")

    if source_db.exists() and not target_db.exists():
        shutil.copy2(source_db, target_db)

    os.environ.setdefault("MULE_DB_PATH", str(target_db))
    os.environ.setdefault("MULE_UPLOAD_DIR", "/tmp/mule-sherlock-uploads")
    Path("/tmp/mule-sherlock-uploads").mkdir(parents=True, exist_ok=True)

from app.main import app
