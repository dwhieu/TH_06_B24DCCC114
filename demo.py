import sys
from common import ACCOUNTING_DB, LOG_FILE, QUARANTINE, TRANSFER, vnd
import shutil
import finance_export as fe
import transfer as tf
import accounting_import as ai


def reset():
    for p in (ACCOUNTING_DB, LOG_FILE):
        if p.exists():
            p.unlink()
    if QUARANTINE.exists():
        shutil.rmtree(QUARANTINE)


def banner(t):
    print("\n" + "=" * 72 + f"\n{t}\n" + "=" * 72)


def scenario_1():
    banner("KỊCH BẢN 1: LUỒNG BÌNH THƯỜNG (không bị can thiệp)")
    reset()
    rows = fe.generate_transactions()
    fin_total = sum(r["amount_vnd"] for r in rows)
    path, m = fe.export_batch(rows, batch_id="20261128_0001")
    tf.transfer()
    ok, _ = ai.import_batch()
    acc = ai.total_in_db()
    print(f"-> Finance: {vnd(fin_total)} | Kế toán: {vnd(acc)} | Chênh lệch: {vnd(fin_total-acc)} | accepted={ok}")
    return fin_total, acc, ok


def scenario_2():
    banner("KỊCH BẢN 2: SỰ CỐ - tệp bị sửa, hệ thống CŨ không kiểm tra")
    reset()
    rows = fe.generate_transactions()
    fin_total = sum(r["amount_vnd"] for r in rows)
    path, m = fe.export_batch(rows, batch_id="20261128_0002")
    d = tf.transfer()
    txn, old, new = tf.tamper_amount(d / path.name)
    print(f"[ATTACK/LỖI] {txn}: {vnd(old)} -> {vnd(new)} (giảm {vnd(old-new)})")
    ok, _ = ai.import_batch(verify_integrity=False)
    acc = ai.total_in_db()
    print(f"-> Finance: {vnd(fin_total)} | Kế toán: {vnd(acc)} | CHÊNH LỆCH: {vnd(fin_total-acc)} | accepted={ok}")
    return fin_total, acc, ok


def scenario_3():
    banner("KỊCH BẢN 3: GIẢI PHÁP - cùng sự cố nhưng có SHA-256 + manifest")
    reset()
    rows = fe.generate_transactions()
    fin_total = sum(r["amount_vnd"] for r in rows)
    path, m = fe.export_batch(rows, batch_id="20261128_0003")
    d = tf.transfer()
    txn, old, new = tf.tamper_amount(d / path.name)
    print(f"[ATTACK/LỖI] {txn}: {vnd(old)} -> {vnd(new)}")
    ok, err = ai.import_batch(verify_integrity=True)
    acc = ai.total_in_db()
    print(f"-> Finance: {vnd(fin_total)} | Kế toán đã nhập: {vnd(acc)} | accepted={ok}")
    print(f"-> Mã lỗi: {err.code if not ok else '-'}")
    return fin_total, acc, ok


if __name__ == "__main__":
    scenario_1(); scenario_2(); scenario_3()
