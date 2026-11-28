import json
import unittest

import accounting_import as ai
import finance_export as fe
import transfer as tf
from common import TRANSFER
from demo import reset


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        reset()
        rows = fe.generate_transactions()
        self.csv, self.m = fe.export_batch(rows, batch_id="T1")
        self.d = tf.transfer()

    def csv_path(self):
        return self.d / self.csv.name

    def test_valid_batch_accepted(self):
        ok, _ = ai.import_batch()
        self.assertTrue(ok)
        self.assertEqual(ai.total_in_db(), self.m["control_totals"]["total_amount_vnd"])

    def test_tampered_amount_rejected_C4(self):
        tf.tamper_amount(self.csv_path())
        ok, err = ai.import_batch()
        self.assertFalse(ok); self.assertEqual(err.code, "C4")
        self.assertEqual(ai.total_in_db(), 0)

    def test_single_byte_change_rejected(self):
        p = self.csv_path(); b = bytearray(p.read_bytes()); b[-3] ^= 1; p.write_bytes(bytes(b))
        ok, err = ai.import_batch()
        self.assertFalse(ok)
        self.assertIn(err.code, ("C4",))

    def test_missing_manifest_rejected_C1(self):
        (self.d / "manifest.json").unlink()
        ok, err = ai.import_batch()
        self.assertFalse(ok); self.assertEqual(err.code, "C1")

    def test_missing_csv_rejected_C2(self):
        self.csv_path().unlink()
        ok, err = ai.import_batch()
        self.assertFalse(ok); self.assertEqual(err.code, "C2")

    def test_truncated_file_rejected_C3(self):
        p = self.csv_path(); p.write_bytes(p.read_bytes()[:-50])
        ok, err = ai.import_batch()
        self.assertFalse(ok); self.assertEqual(err.code, "C3")

    def test_attacker_updates_manifest_hash_too(self):
        """Kẻ tấn công sửa CSV rồi tính lại hash trong manifest: SHA-256 đơn thuần
        KHÔNG phát hiện được, nhưng control total (C6) vẫn bắt được."""
        from common import sha256_file
        tf.tamper_amount(self.csv_path())
        mp = self.d / "manifest.json"
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["file"]["sha256"] = sha256_file(self.csv_path())
        m["file"]["size_bytes"] = self.csv_path().stat().st_size
        mp.write_text(json.dumps(m), encoding="utf-8")
        ok, err = ai.import_batch()
        self.assertFalse(ok); self.assertEqual(err.code, "C6")

    def test_replay_rejected_C8(self):
        self.assertTrue(ai.import_batch()[0])
        tf.transfer()  # gửi lại cùng lô
        ok, err = ai.import_batch()
        self.assertFalse(ok); self.assertEqual(err.code, "C8")


if __name__ == "__main__":
    unittest.main()
