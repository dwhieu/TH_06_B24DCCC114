import csv
import json
import shutil
import sqlite3
from datetime import datetime

from common import (ACCOUNTING_DB, CSV_COLUMNS, LOG_FILE, QUARANTINE, TRANSFER,
                    sha256_file, vnd)


class IntegrityError(Exception):
    def __init__(self, code, message):
        super().__init__(f"[{code}] {message}")
        self.code = code


def _log(msg):
    line = f"{datetime.now().isoformat(timespec='seconds')} {msg}"
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)


def init_db(db=ACCOUNTING_DB):
    con = sqlite3.connect(db)
    con.executescript("""
    CREATE TABLE IF NOT EXISTS revenue_txn(
        txn_id TEXT PRIMARY KEY, student_id TEXT, student_name TEXT, term TEXT,
        amount_vnd INTEGER NOT NULL, paid_at TEXT, channel TEXT, batch_id TEXT);
    CREATE TABLE IF NOT EXISTS import_batch(
        batch_id TEXT PRIMARY KEY, sha256 TEXT, record_count INTEGER,
        total_amount_vnd INTEGER, imported_at TEXT);
    """)
    con.commit()
    return con


def verify(inbox=TRANSFER):
    """Kiểm tra toàn vẹn. Trả về (manifest, rows). Raise IntegrityError nếu sai."""
    mpath = inbox / "manifest.json"
    if not mpath.exists():
        raise IntegrityError("C1", "Thiếu manifest.json")
    try:
        m = json.loads(mpath.read_text(encoding="utf-8"))
        name, exp_hash = m["file"]["name"], m["file"]["sha256"]
        exp_size = m["file"]["size_bytes"]
        exp_cnt = m["control_totals"]["record_count"]
        exp_sum = m["control_totals"]["total_amount_vnd"]
        batch_id = m["batch_id"]
    except (ValueError, KeyError) as e:
        raise IntegrityError("C1", f"manifest.json sai cấu trúc: {e!r}")

    cpath = inbox / name
    if not cpath.exists():
        raise IntegrityError("C2", f"Thiếu tệp dữ liệu {name}")
    if cpath.stat().st_size != exp_size:
        raise IntegrityError("C3", f"Kích thước {cpath.stat().st_size} != {exp_size}")

    actual = sha256_file(cpath)
    if actual != exp_hash:
        raise IntegrityError("C4", f"SHA-256 không khớp\n    manifest: {exp_hash}\n    thực tế : {actual}")

    with open(cpath, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        if rd.fieldnames != CSV_COLUMNS:
            raise IntegrityError("C5", f"Sai tiêu đề cột: {rd.fieldnames}")
        rows = list(rd)

    if len(rows) != exp_cnt:
        raise IntegrityError("C6", f"Số bản ghi {len(rows)} != {exp_cnt}")
    ids = set()
    total = 0
    for r in rows:
        if r["txn_id"] in ids:
            raise IntegrityError("C7", f"Trùng txn_id {r['txn_id']}")
        ids.add(r["txn_id"])
        if not r["amount_vnd"].isdigit() or int(r["amount_vnd"]) <= 0:
            raise IntegrityError("C7", f"Số tiền không hợp lệ ở {r['txn_id']}")
        total += int(r["amount_vnd"])
    if total != exp_sum:
        raise IntegrityError("C6", f"Tổng tiền {vnd(total)} != {vnd(exp_sum)}")
    return m, rows


def import_batch(inbox=TRANSFER, db=ACCOUNTING_DB, verify_integrity=True):
    """Nhập lô dữ liệu. verify_integrity=False chỉ dùng để mô phỏng hệ thống CŨ (không kiểm tra)."""
    con = init_db(db)
    try:
        if verify_integrity:
            m, rows = verify(inbox)
            if con.execute("SELECT 1 FROM import_batch WHERE batch_id=?", (m["batch_id"],)).fetchone():
                raise IntegrityError("C8", f"Lô {m['batch_id']} đã được nhập trước đó")
        else:  # luồng cũ: tin tưởng tuyệt đối vào CSV
            m = json.loads((inbox / "manifest.json").read_text(encoding="utf-8"))
            with open(inbox / m["file"]["name"], newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))

        with con:  # 1 transaction: hoặc nhập hết, hoặc không nhập gì
            con.executemany(
                "INSERT INTO revenue_txn VALUES (?,?,?,?,?,?,?,?)",
                [(r["txn_id"], r["student_id"], r["student_name"], r["term"],
                  int(r["amount_vnd"]), r["paid_at"], r["channel"], m["batch_id"]) for r in rows])
            con.execute("INSERT INTO import_batch VALUES (?,?,?,?,?)",
                        (m["batch_id"], m["file"]["sha256"], len(rows),
                         sum(int(r["amount_vnd"]) for r in rows),
                         datetime.now().isoformat(timespec="seconds")))
        _log(f"[ACCOUNTING] ACCEPTED lô {m['batch_id']}: {len(rows)} bản ghi, "
             f"tổng {vnd(sum(int(r['amount_vnd']) for r in rows))}")
        return True, m
    except IntegrityError as e:
        _log(f"[ACCOUNTING] REJECTED {e}")
        quarantine(inbox)
        return False, e
    finally:
        con.close()


def quarantine(inbox=TRANSFER):
    QUARANTINE.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    dest = QUARANTINE / stamp
    dest.mkdir(exist_ok=True)
    for f in inbox.glob("*"):
        shutil.move(str(f), dest / f.name)
    _log(f"[ACCOUNTING] Đã cách ly tệp vào {dest.name}/ và cảnh báo Phòng Tài chính")


def total_in_db(db=ACCOUNTING_DB):
    con = sqlite3.connect(db)
    try:
        return con.execute("SELECT COALESCE(SUM(amount_vnd),0) FROM revenue_txn").fetchone()[0]
    finally:
        con.close()
