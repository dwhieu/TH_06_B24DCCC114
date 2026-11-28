import csv
import shutil

from common import OUTBOX, TRANSFER


def transfer(src=OUTBOX, dst=TRANSFER):
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    files = sorted(src.glob("*.csv")) + [src / "manifest.json"]
    for f in files:
        shutil.copy2(f, dst / f.name)
    return dst


def tamper_amount(csv_path, row_index: int = 4, new_amount: int = 10_500_000):
    """Mô phỏng sự cố: 1 giao dịch 17.250.000 bị sửa thành 10.500.000 (cùng độ dài) trên đường truyền
    -> doanh thu lệch đúng 6.750.000 đồng."""
    with open(csv_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    old = int(rows[row_index]["amount_vnd"])
    rows[row_index]["amount_vnd"] = str(new_amount)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows[row_index]["txn_id"], old, new_amount
