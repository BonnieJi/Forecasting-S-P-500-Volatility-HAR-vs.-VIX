import sys
sys.dont_write_bytecode = True

import copy
import tempfile
import unittest
from pathlib import Path

from extraction_v2 import guidance, schema, timestamps


def side(low=None, high=None, form="range", value=None, source="current", quote="current quote", unit="million"):
    return dict(status="available", form=form, low=low, high=high, value=value, unit=unit,
                currency="USD", qualifier="exact", statement=None, extraction_type="explicit",
                source_accession=source, source_text=quote)


def missing():
    d = {k: None for k in schema.GUIDANCE_SIDE}
    d["status"] = "unavailable"
    return d


def item(cur=None, prev=None, said=None):
    prev = side(100, 120, source="earlier", quote="previous quote") if prev is None else prev
    return dict(metric="revenue", scope="company", basis="GAAP", fiscal_period="2025",
                period_type="annual", current=cur or side(110, 130), previous=prev,
                comparability="unavailable" if prev["status"] == "unavailable" else "comparable",
                stated_change={"direction": said, "source_text": "current quote"} if said else None,
                notes=None)


class GuidanceTests(unittest.TestCase):
    def direction(self, g):
        return guidance.finalize_item(g)["direction"]

    def test_calculated_raise_and_midpoint(self):
        g = guidance.finalize_item(item())
        self.assertEqual((g["direction"], g["comparison_type"]), ("raised", "calculated"))
        self.assertEqual(g["current"]["midpoint"]["value"], 120)
        self.assertEqual(g["midpoint_change"]["value"], 10)

    def test_lowered(self):
        self.assertEqual(self.direction(item(side(90, 110))), "lowered")

    def test_equal_values_are_not_reaffirmation(self):
        self.assertEqual(self.direction(item(side(100, 120))), "unclear")
        self.assertEqual(self.direction(item(side(100, 120), said="reaffirmed")), "reaffirmed")

    def test_missing_previous_is_unknown(self):
        g = guidance.finalize_item(item(prev=missing()))
        self.assertEqual(g["direction"], "unknown")
        self.assertEqual(g["comparison_type"], "unavailable")
        self.assertEqual(self.direction(item(prev=missing(), said="raised")), "unknown")
        self.assertEqual(self.direction(item(prev=missing(), said="newly_issued")), "newly_issued")

    def test_withdrawal_and_conflict(self):
        withdrawn = side(form="withdrawn", unit="million")
        self.assertEqual(self.direction(item(withdrawn, said="withdrawn")), "withdrawn")
        g = guidance.finalize_item(item(side(90, 110), said="raised"))
        self.assertEqual(g["direction"], "unclear")
        self.assertTrue(g["conflicts"])

    def test_narrowing(self):
        g = guidance.finalize_item(item(side(105, 115), said="reaffirmed"))
        self.assertEqual(g["direction"], "reaffirmed")
        self.assertEqual(g["range_change"], "narrowed")
        self.assertEqual(self.direction(item(side(105, 115))), "unclear")

    def test_unit_conversion(self):
        cur = side(.11, .13, unit="billion")
        self.assertEqual(self.direction(item(cur)), "raised")

    def test_source_validation(self):
        docs = {"current": "current quote", "earlier": "previous quote"}
        rec = {"accession": "current", "guidance": [item()]}
        self.assertEqual(schema.check_guidance(rec, docs), [])
        bad = copy.deepcopy(rec)
        bad["guidance"][0]["previous"]["source_accession"] = "future"
        self.assertTrue(schema.check_guidance(bad, docs))


class TimestampTests(unittest.TestCase):
    def evidence(self, time, source):
        return dict(accession="a", published_at=time, source=source,
                    source_kind="newswire_publication", verified=True, verification_note="Checked archived release.")

    def test_separate_unknown_fields(self):
        r = timestamps.make_record("a", "2025-01-02", "2025-01-02T21:00:00Z", (), "2025-01-02T21:05:00Z")
        self.assertIsNone(r["verified_public_availability_utc"])
        self.assertEqual(r["public_availability_status"], "unknown")
        self.assertEqual(timestamps.decision_status(r, "2025-01-03T21:00:00Z"), "unknown")

    def test_earliest_verified_publication(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "ledger.jsonl"
            timestamps.record_publication(self.evidence("2025-01-02T21:02:00Z", "second"), p)
            timestamps.record_publication(self.evidence("2025-01-02T16:00:00-05:00", "first"), p)
            timestamps.record_first_seen("a", "2025-01-02T21:10:00Z", p)
            r = timestamps.from_ledger("a", path=p)
            self.assertEqual(r["verified_public_availability_source"], "first")
            self.assertIsNone(r["sec_acceptance_utc"])
            self.assertEqual(r["pipeline_first_seen_utc"], "2025-01-02T21:10:00+00:00")

    def test_reject_unverified_or_date_only(self):
        e = self.evidence("2025-01-02", "source")
        with self.assertRaises(ValueError):
            timestamps.make_record("a", publications=[e])
        e = self.evidence("2025-01-02T21:00:00Z", "source")
        e["verified"] = False
        with self.assertRaises(ValueError):
            timestamps.make_record("a", publications=[e])


if __name__ == "__main__":
    unittest.main()
