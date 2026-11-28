import csv
import json
import random
import shutil
from datetime import datetime, timedelta

from common import OUTBOX, CSV_COLUMNS, sha256_file, vnd

SCHEMA_VERSION = "1.0"


def generate_transactions(n: int = 20, seed: int = 2026):
    """Sinh dữ liệu giao dịch học phí mẫu. Có 1 giao dịch 17.250.000đ để mô phỏng sự cố."""
    rnd = random.Random(seed)
    names = ["Nguyễn Văn An", "Trần Thị Bình", "Lê Hoàng Cường", "Phạm Minh Dũng",
             "Hoàng Thu Hà", "Vũ Quang Huy", "Đặng Thị Lan", "Bùi Văn Nam",
             "Đỗ Thanh Phong", "Ngô Thị Quyên"]
    channels = ["VIETQR", "BANK_TRANSFER", "COUNTER", "EWALLET"]
    base = datetime(2026, 11, 1, 8, 0, 0)
    rows = []
    for i in range(1, n + 1):
        amount = rnd.choice([8_500_000, 9_750_000, 10_200_000, 11_300_000, 14_000_000])
        rows.append({
            "txn_id": f"HP2026{i:05d}",
            "student_id": f"B21DCCN{rnd.randint(100, 999)}",
            "student_name": rnd.choice(names),
            "term": "2026-2027_HK1",
            "amount_vnd": amount,
            "paid_at": (base + timedelta(hours=rnd.randint(1, 600))).strftime("%Y-%m-%d %H:%M:%S"),
            "channel": rnd.choice(channels),
        })
    rows[4]["amount_vnd"] = 17_250_000  # giao dịch sẽ bị sửa trong kịch bản sự cố
    return rows


def export_batch(rows, batch_id: str = None, outbox=OUTBOX):
    """Ghi CSV, tính SHA-256, ghi manifest.json. Trả về (đường dẫn csv, manifest dict)."""
    if outbox.exists():
        shutil.rmtree(outbox)
    outbox.mkdir(parents=True)

    batch_id = batch_id or datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_name = f"tuition_txn_{batch_id}.csv"
    csv_path = outbox / csv_name

    # newline="" + utf-8 (không BOM) + dấu xuống dòng \n cố định -> hash ổn định giữa các HĐH
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "batch_id": batch_id,
        "source_system": "PTIT-FINANCE",
        "target_system": "PTIT-ACCOUNTING-RECON",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "file": {
            "name": csv_name,
            "size_bytes": csv_path.stat().st_size,
            "sha256": sha256_file(csv_path),
            "encoding": "utf-8",
            "columns": CSV_COLUMNS,
        },
        "control_totals": {
            "record_count": len(rows),
            "total_amount_vnd": sum(r["amount_vnd"] for r in rows),
        },
    }
    # Ghi manifest SAU csv; manifest tự nó cũng có thể được ký/ băm riêng (xem báo cáo, mục mở rộng)
    with open(outbox / "manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return csv_path, manifest


if __name__ == "__main__":
    rows = generate_transactions()
    path, m = export_batch(rows)
    print(f"[FINANCE] Đã xuất {m['control_totals']['record_count']} giao dịch, "
          f"tổng {vnd(m['control_totals']['total_amount_vnd'])}")
    print(f"[FINANCE] SHA-256: {m['file']['sha256']}")
    print(f"[FINANCE] Tệp: {path}")
