"""Offline checks. Run with: python -m unittest"""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from eventkit import fundamentals, identity, inference, sim, taxonomy, timing

SESSIONS = pd.bdate_range("2024-01-02", "2026-12-24").drop(
    [pd.Timestamp("2024-11-28"), pd.Timestamp("2024-07-04")])


def filing(accession, accepted, cover, exhibit="", form="8-K", cik="17843", ticker="CRS"):
    documents = [{"type": form, "name": "a.htm", "html": f"<p>Item 2.02 Results. {cover} Item 9.01 Exhibits</p>"}]
    if exhibit:
        documents.append({"type": "EX-99.1", "name": "b.htm", "html": f"<p>{exhibit}</p>"})
    row = {"cik": cik, "ticker": ticker, "form": form, "accession": accession,
           "accepted_at": accepted, "filing_date": accepted[:10]}
    return {**row, **identity.describe(row, documents)}


class Identity(unittest.TestCase):
    slides = "On July 30, 2026, Acme held its fourth quarter fiscal year 2026 earnings call. A copy of the slides presented is furnished."
    release = "On July 30, 2026, Acme issued a press release announcing fiscal year 2026 fourth quarter results for the period ended June 30, 2026."

    def test_release_and_slides_are_one_event_and_release_is_primary(self):
        events, _ = identity.group([
            filing("A-1", "2026-07-30T20:15:48Z", self.slides, "Fourth quarter results"),
            filing("A-2", "2026-07-30T20:22:41Z", self.release, "Acme reports fourth quarter results"),
        ])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["accession"], "A-2")
        self.assertEqual(events[0]["filing_accessions"], ["A-1", "A-2"])
        self.assertEqual(events[0]["event_id"], "CIK0000017843:2026-06-30:results")

    def test_preliminary_and_final_results_stay_separate_but_linked(self):
        events, _ = identity.group([
            filing("B-1", "2025-04-29T20:37:00Z", "On April 29, 2025, Acme issued a press release announcing preliminary financial results for the quarter ended March 31, 2025.", "Preliminary results"),
            filing("B-2", "2025-05-06T20:07:00Z", "On May 6, 2025, Acme issued a press release announcing financial results for the quarter ended March 31, 2025.", "Acme announces results"),
        ])
        self.assertEqual([e["stage"] for e in events], ["pre_announcement", "results"])
        self.assertEqual(events[0]["related_events"], [events[1]["event_id"]])

    def test_minutes_apart_is_not_enough_to_merge(self):
        events, decisions = identity.group([
            filing("C-1", "2025-05-06T20:00:00Z", "On May 6, 2025, Acme issued a press release announcing results for the quarter ended March 31, 2025.", "Acme announces results"),
            filing("C-2", "2025-05-06T20:01:00Z", "On May 6, 2025, Acme issued a press release announcing an agreement.", "Acme announces results of a tender"),
        ])
        self.assertEqual(len(events), 2)
        self.assertEqual(decisions[0]["reason"], "undecided")
        self.assertTrue(any(e["needs_review"] for e in events))

    def test_amendment_joins_its_original(self):
        events, _ = identity.group([
            filing("D-1", "2025-02-18T21:04:00Z", "On February 18, 2025, Acme issued a press release announcing results for the quarter ended December 31, 2024.", "Acme reports results"),
            filing("D-2", "2025-02-20T00:03:00Z", "On February 18, 2025, Acme announced its results for its quarter ended December 31, 2024. This amends the original.", form="8-K/A"),
        ])
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["accession"], "D-1")
        self.assertEqual(events[0]["amended_by"], ["D-2"])


class Timing(unittest.TestCase):
    def place(self, when):
        return timing.next_open(SESSIONS, when), timing.reaction_session(SESSIONS, when)

    def test_before_open_trades_the_same_day(self):
        entry, reaction = self.place("2024-01-23T12:00:00Z")  # 7:00 am in New York
        self.assertEqual((entry, reaction), (pd.Timestamp("2024-01-23"),) * 2)

    def test_during_the_session_waits_for_a_price_we_have(self):
        entry, reaction = self.place("2024-01-23T17:00:00Z")  # noon
        self.assertEqual(entry, pd.Timestamp("2024-01-24"))
        self.assertEqual(reaction, pd.Timestamp("2024-01-23"))

    def test_after_close_goes_to_the_next_session(self):
        entry, reaction = self.place("2024-01-26T21:10:00Z")  # Friday 4:10 pm
        self.assertEqual((entry, reaction), (pd.Timestamp("2024-01-29"),) * 2)

    def test_daylight_saving_moves_the_open_in_utc(self):
        self.assertEqual(timing.open_at("2024-01-23").hour, 14)
        self.assertEqual(timing.open_at("2024-07-23").hour, 13)

    def test_early_close(self):
        self.assertEqual(timing.session_bucket(SESSIONS, "2024-11-29T19:00:00Z"), "post_market")

    def test_late_filing_is_public_the_next_business_day(self):
        public = timing.sec_public_at("2025-02-20T00:03:53Z", "2025-02-20")  # 7:03 pm on the 19th
        self.assertEqual(public, pd.Timestamp("2025-02-20T11:00:00Z"))

    def test_news_already_traded_is_stale(self):
        self.assertEqual(timing.sessions_missed(SESSIONS, "2024-01-25", "2024-01-29T21:23:00Z"), 2)
        self.assertEqual(timing.sessions_missed(SESSIONS, "2024-02-14", "2024-02-15T12:45:00Z"), 0)
        held = timing.sessions_missed(SESSIONS, "2026-07-30", "2026-07-30T20:37:00Z", "2026-07-30")
        self.assertEqual(held, 1)

    def test_first_seen_never_changes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "seen.csv"
            timing.record_first_seen(["X"], pd.Timestamp("2026-01-01T00:00:00Z"), path)
            timing.record_first_seen(["X", "Y"], pd.Timestamp("2026-01-02T00:00:00Z"), path)
            self.assertTrue(timing.read_ledger(path)["X"].startswith("2026-01-01"))


class Economics(unittest.TestCase):
    def test_same_beat_different_quarter(self):
        a = {"revenue_surprise_pct": 0.08, "guidance_direction": "raised", "operating_margin_change_bps": 120}
        b = {"revenue_surprise_pct": 0.08, "guidance_direction": "lowered", "operating_margin_change_bps": -150}
        self.assertEqual(taxonomy.economic_label(taxonomy.components(a)), "favorable")
        self.assertEqual(taxonomy.economic_label(taxonomy.components(b)), "mixed")
        self.assertEqual(taxonomy.components(b)["guidance_sign"], -1)

    def test_statement_ignores_hidden_and_year_to_date_columns(self):
        html = """(in millions)<table>
        <tr><td></td><td style="display:none"></td><td colspan=2>Three Months Ended</td><td colspan=2>Nine Months Ended</td></tr>
        <tr><td></td><td>June 28, 2026</td><td>June 29, 2025</td><td>June 28, 2026</td><td>June 29, 2025</td></tr>
        <tr><td>Total revenues</td><td>9,947</td><td>10,365</td><td>32,798</td><td>33,013</td></tr>
        <tr><td>Operating income</td><td>1,626</td><td>2,762</td><td>7,302</td><td>9,437</td></tr>
        <tr><td>Diluted earnings per share</td><td>1.87</td><td>2.43</td><td>11.53</td><td>7.79</td></tr></table>"""
        found, unit = fundamentals.income_statement(html, pd.Timestamp("2026-07-29"))
        self.assertEqual(found["revenue"], (9947.0, 10365.0))
        self.assertEqual(found["eps_diluted"], (1.87, 2.43))
        self.assertEqual(unit, 1e6)

    def test_quarter_named_by_fiscal_year_is_not_full_year_guidance(self):
        text = "Outlook for the second quarter of fiscal 2027 is as follows: Revenue is expected to be $91.0 billion, plus or minus 2%."
        self.assertEqual(fundamentals.revenue_guidance(text, 81.6e9)["next_quarter"], 91e9)

    def test_consensus_after_the_announcement_is_rejected(self):
        frame = pd.DataFrame([
            {"ticker": "X", "period_end": "2026-06-30", "metric": "revenue", "estimate": 100, "as_of": "2026-07-28", "source": "s"},
            {"ticker": "X", "period_end": "2026-06-30", "metric": "revenue", "estimate": 110, "as_of": "2026-07-31", "source": "s"},
        ])
        frame["period_end"], frame["as_of"] = pd.to_datetime(frame.period_end), pd.to_datetime(frame.as_of, utc=True)
        event = {"ticker": "X", "period_end": pd.Timestamp("2026-06-30"), "announced_on": pd.Timestamp("2026-07-30"),
                 "first_accepted_at": "2026-07-30T20:00:00Z"}
        self.assertEqual(fundamentals.consensus_for(frame, event, "revenue").estimate, 100)


class Statistics(unittest.TestCase):
    def test_shared_weekly_shocks_widen_the_error_bar(self):
        rng = np.random.default_rng(1)
        shock = np.repeat(rng.normal(0, 0.05, 40), 8)
        values = shock + rng.normal(0, 0.01, 320)
        weeks = np.repeat(np.arange(40), 8)
        result = inference.mean_test(values, np.tile(np.arange(8), 40), weeks)
        self.assertGreater(result["se_clustered"], 2 * result["se_naive"])
        self.assertLess(result["effective_n"], 80)

    def test_folds_never_train_on_the_future_or_the_tested_company(self):
        days = pd.bdate_range("2024-01-02", periods=300)
        frame = pd.DataFrame({"reaction_day": days, "exit_day": days + pd.Timedelta(days=9),
                              "ticker": [f"T{i % 10}" for i in range(300)]})
        for train, test in inference.folds(frame, "2024Q3", hold_out_companies=True):
            self.assertLess(train.exit_day.max(), test.reaction_day.min())
            self.assertFalse(set(train.ticker) & set(test.ticker))

    def test_simulator_refuses_look_ahead(self):
        order = {"event_id": "E", "ticker": "X", "side": 1, "entry": pd.Timestamp("2024-01-23"),
                 "available_at": "2024-01-24T00:00:00Z", "decision_at": "2024-01-23T21:00:00Z", "entry_at": "2024-01-24T14:30:00Z"}
        prices = pd.DataFrame({"date": ["2024-01-23"], "ticker": ["SPY"]})
        with self.assertRaises(ValueError):
            sim.simulate([order], prices)


if __name__ == "__main__":
    unittest.main()
