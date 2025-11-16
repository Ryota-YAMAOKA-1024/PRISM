import shutil
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "prism.db"
BACK = ROOT / "backup"

BACK.mkdir(exist_ok=True)

stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
dest = BACK / f"prism_{stamp}.db"

if DB.exists():
    shutil.copy(DB, dest)
    print(f"Backup created: {dest}")
else:
    print("No prism.db found.")
