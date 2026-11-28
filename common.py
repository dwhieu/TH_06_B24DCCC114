import hashlib
from pathlib import Path

BASE = Path(__file__).resolve().parent
OUTBOX = BASE / "finance_outbox"        
TRANSFER = BASE / "transfer_inbox"      
QUARANTINE = BASE / "quarantine"        
ACCOUNTING_DB = BASE / "accounting.db"  
LOG_FILE = BASE / "integration.log"

CSV_COLUMNS = ["txn_id", "student_id", "student_name", "term",
               "amount_vnd", "paid_at", "channel"]


def sha256_file(path: Path, chunk: int = 65536) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def vnd(n: int) -> str:
    return f"{n:,}".replace(",", ".") + " đ"
