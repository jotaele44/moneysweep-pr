import csv
import hashlib
import io
import unittest

from moneysweep.entity_network.influence_flow_lineage_audit import FIELDS, REASON, audit


class InfluenceMoneyFlowLineageTests(unittest.TestCase):
    def setUp(self):
        data = io.StringIO(newline="")
        writer = csv.DictWriter(data, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerow(
            {
                "source": "synthetic\r\nmultiline",
                "flow_type": "MONEY_CONTRIBUTION",
                "transaction_type": "contributes_to",
            }
        )
        writer.writerow({"edge_type": "subcontracts_to"})
        for term in ("funds_asset", "funds_ngo"):
            writer.writerow({"flow_type": "MONEY_FUNDING", "transaction_type": term})
        self.raw = data.getvalue().encode()
        self.sha = hashlib.sha256(self.raw).hexdigest()
        self.ledger = [
            {"locator": f"{self.sha}#{ordinal}", "status": "UNRESOLVED", "reason": REASON}
            for ordinal in (1, 3, 4)
        ]

    def test_reconciles_logical_rows_without_admission(self):
        self.assertEqual(
            audit(self.raw, self.sha, self.ledger),
            {"flow_rows": 3, "admitted": 0, "unresolved": 3},
        )

    def test_rejects_missing_duplicate_unknown_and_invented_admission(self):
        first, *rest = self.ledger
        for ledger, reason in (
            (rest, "MISSING_LOCATOR"),
            ([*self.ledger, first], "DUPLICATE_LOCATOR"),
            ([dict(first, locator="invented"), *rest], "UNKNOWN_LOCATOR"),
            ([dict(first, status="ADMITTED"), *rest], "UNPROVEN_DISPOSITION"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(ValueError, reason):
                audit(self.raw, self.sha, ledger)

    def test_rejects_hash_drift(self):
        with self.assertRaisesRegex(ValueError, "HASH_MISMATCH"):
            audit(self.raw + b"\n", self.sha, self.ledger)
