"""Read-only audit of historical event timestamps.

Builds an independent NYSE calendar and compares it with saved events and SEC metadata.
"""
import sys

sys.dont_write_bytecode = True

import gzip
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NY = "America/New_York"


def easter(year):
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = (h + l - 7 * m + 114) % 31 + 1
    return date(year, month, day)


def nth_weekday(year, month, weekday, n):
    d = date(year, month, 1)
    d += timedelta(days=(weekday - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


def nyse_holidays(year):
    def observed(d, new_year=False):
        if d.weekday() == 5:
            return None if new_year else d - timedelta(days=1)
        if d.weekday() == 6:
            return d + timedelta(days=1)
        return d

    memorial = date(year, 5, 31)
    memorial -= timedelta(days=memorial.weekday())
    days = {
        observed(date(year, 1, 1), True),
        nth_weekday(year, 1, 0, 3),
        nth_weekday(year, 2, 0, 3),
        easter(year) - timedelta(days=2),
        memorial,
        observed(date(year, 6, 19)),
        observed(date(year, 7, 4)),
        nth_weekday(year, 9, 0, 1),
        nth_weekday(year, 11, 3, 4),
        observed(date(year, 12, 25)),
    }
    days.discard(None)
    if year == 2025:
        days.add(date(2025, 1, 9))  # National day of mourning for President Carter
    return {pd.Timestamp(d) for d in days}


def calendar(start="2023-01-01", end="2027-12-31"):
    holidays = set()
    for y in range(pd.Timestamp(start).year, pd.Timestamp(end).year + 1):
        holidays |= nyse_holidays(y)
    days = pd.bdate_range(start, end)
    return pd.DatetimeIndex([d for d in days if d not in holidays]), holidays


def close_time(day):
    d = pd.Timestamp(day)
    thanksgiving = pd.Timestamp(nth_weekday(d.year, 11, 3, 4))
    early = d == thanksgiving + pd.Timedelta(days=1)
    if d.month == 12 and d.day == 24 and d.weekday() < 5:
        early = True
    if d.month == 7 and d.day == 3 and d.weekday() < 4:
        early = True
    return local(d, 13 if early else 16, 0), early


def local(day, hour, minute):
    return (pd.Timestamp(day).normalize() + pd.Timedelta(hours=hour, minutes=minute)).tz_localize(NY)


def utc(x):
    if x is None or (not isinstance(x, (list, dict)) and pd.isna(x)):
        return pd.NaT
    t = pd.Timestamp(x)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def iso(t):
    return None if t is None or pd.isna(t) else pd.Timestamp(t).isoformat()


def daystr(x):
    return None if x is None or pd.isna(x) else str(pd.Timestamp(x).date())


def assign(t, sessions):
    """Reaction session: first session with at least 30 minutes left after t."""
    if t is None or pd.isna(t):
        return None, None, None
    lt = t.tz_convert(NY)
    d = lt.tz_localize(None).normalize()
    for s in sessions[sessions >= d][:10]:
        close, _ = close_time(s)
        if close - lt >= pd.Timedelta(minutes=30):
            pos = sessions.get_loc(s)
            return s, close, sessions[pos + 1]
    return None, None, None


def session_class(t, sessions):
    lt = t.tz_convert(NY)
    d = lt.tz_localize(None).normalize()
    if d not in sessions:
        return "weekend" if d.weekday() >= 5 else "market_holiday"
    if lt < local(d, 9, 30):
        return "pre_market"
    close, _ = close_time(d)
    if lt < close:
        return "during_market"
    return "after_hours"


def compact_sec(live):
    """Keep only the metadata needed to reproduce the audit."""
    out = {"retrieved_at_utc": live["retrieved_at_utc"], "companies": {}}
    for cik, s in live["companies"].items():
        r = s["recent"]
        filings = []
        for i, acc in enumerate(r["accessionNumber"]):
            if r["form"][i] in ("8-K", "8-K/A", "6-K", "6-K/A"):
                filings.append({
                    "accession": acc, "form": r["form"][i], "filing_date": r["filingDate"][i],
                    "accepted": r["acceptanceDateTime"][i], "items": r["items"][i],
                })
        b = (s.get("addresses") or {}).get("business") or {}
        out["companies"][cik] = {
            "name": s.get("name"), "tickers": s.get("tickers"), "exchanges": s.get("exchanges"),
            "incorporation": s.get("stateOfIncorporationDescription") or s.get("stateOfIncorporation"),
            "business_country": b.get("countryCode") or b.get("stateOrCountry"),
            "business_foreign": bool(b.get("isForeignLocation")),
            "filings": filings,
        }
    return out


def run(sec_snapshot):
    events = json.loads((ROOT / "out" / "events.json").read_text())
    sessions, holidays = calendar()
    prices = pd.read_csv(ROOT / "cache" / "prices.csv", parse_dates=["date"])
    spy = pd.DatetimeIndex(sorted(prices.loc[prices.ticker == "SPY", "date"].unique()))
    expected = sessions[(sessions >= spy.min()) & (sessions <= spy.max())]
    calendar_check = {
        "price_start": daystr(spy.min()), "price_end": daystr(spy.max()),
        "spy_days_not_in_nyse_calendar": [daystr(d) for d in spy.difference(expected)],
        "nyse_days_missing_from_spy": [daystr(d) for d in expected.difference(spy)],
    }
    ledger = pd.read_csv(ROOT / "data" / "first_seen.csv", dtype=str)
    first_seen = dict(zip(ledger.accession, ledger.first_seen_utc))
    sample = pd.read_csv(ROOT / "reports" / "controlled_model_comparison" / "frozen_sample.csv")
    panel = sample.set_index("event_id")
    trades = pd.read_csv(ROOT / "reports" / "controlled_model_comparison" / "trades.csv")
    base_trades = trades[(trades.model == "ridge_A") & (trades.variant == "existing_rule")].set_index("event_id")

    index = {}
    for cik, s in sec_snapshot["companies"].items():
        for f in s["filings"]:
            index[f["accession"]] = {**f, "cik": cik}

    rows = []
    for ev in events:
        acc = ev["accession"]
        cik = str(int(ev["cik"]))
        company = sec_snapshot["companies"].get(cik, {})
        meta = index.get(acc, {})
        with gzip.open(ROOT / "cache" / "filings" / f"{acc}.json.gz", "rt", encoding="utf-8") as h:
            doc = json.load(h)
        header = doc.get("accepted_local")
        header_utc = pd.Timestamp(header).tz_localize(NY).tz_convert("UTC") if header else pd.NaT
        accepted = utc(ev.get("accepted_at"))
        authoritative = utc(meta.get("accepted")) if meta else header_utc
        lt = authoritative.tz_convert(NY)
        d = lt.tz_localize(None).normalize()

        assigned = pd.Timestamp(ev["reaction_session"]) if ev.get("reaction_session") else pd.NaT
        decision = close_time(assigned)[0].tz_convert("UTC") if not pd.isna(assigned) else pd.NaT
        next_entry = sessions[sessions > assigned][0] if not pd.isna(assigned) else pd.NaT
        exp_day, exp_decision, exp_entry = assign(authoritative, sessions)
        delayed = assign(authoritative + pd.Timedelta(minutes=15), sessions)[0]
        delayed60 = assign(authoritative + pd.Timedelta(minutes=60), sessions)[0]
        delayed_next = assign(authoritative + pd.Timedelta(hours=24), sessions)[0]

        cls = session_class(authoritative, sessions)
        is_session = d in sessions
        open_gap = (lt - local(d, 9, 30)).total_seconds() / 60 if is_session else np.nan
        close_gap = (lt - close_time(d)[0]).total_seconds() / 60 if is_session else np.nan

        # Same-day SEC current reports for this company, including linked and unlinked filings.
        same_day = []
        for f in company.get("filings", []):
            ft = utc(f["accepted"]).tz_convert(NY)
            if ft.date() == lt.date() and f["accession"] != acc:
                same_day.append(f["accession"])

        linked_late, linked_unknown = [], []
        for other in ev.get("filing_accessions") or []:
            if other == acc:
                continue
            m = index.get(other)
            if not m:
                linked_unknown.append(other)
            elif utc(m["accepted"]) >= decision:
                linked_late.append(other)

        announced = daystr(ev.get("announced_on"))
        earlier_announcement = bool(announced and announced < daystr(d))
        seen = first_seen.get(acc)
        linked_seen = [first_seen[a] for a in (ev.get("filing_accessions") or []) if a in first_seen]
        seen = seen or (linked_seen[0] if linked_seen else None)

        errors, flags = [], []
        if not meta:
            errors.append("accession_missing_from_sec_submissions")
        if pd.isna(header_utc) or header_utc != accepted:
            errors.append("cached_header_acceptance_mismatch")
        if meta and utc(meta["accepted"]) != accepted:
            errors.append("sec_submissions_acceptance_mismatch")
        if meta and meta["filing_date"] != ev.get("filing_date"):
            errors.append("sec_filing_date_mismatch")
        if meta and meta["filing_date"] != daystr(d):
            flags.append("filing_date_differs_from_acceptance_date")
        if daystr(assigned) != daystr(exp_day):
            errors.append("reaction_day_mismatch")
        if daystr(assigned) != daystr(delayed):
            errors.append("reaction_day_mismatch_with_15_minute_delay")
        if not pd.isna(assigned) and assigned not in sessions:
            errors.append("reaction_day_not_nyse_session")
        recorded_class = {"post_market": "after_hours", "regular": "during_market"}.get(
            ev.get("session_bucket"), ev.get("session_bucket"))
        if recorded_class != cls:
            errors.append("session_class_mismatch")

        in_panel = ev["event_id"] in panel.index
        evaluated = bool(panel.at[ev["event_id"], "evaluated"]) if in_panel else False
        if in_panel:
            p = panel.loc[ev["event_id"]]
            if utc(p.decision_at) != decision:
                errors.append("panel_decision_mismatch")
            if daystr(utc(p.entry_at).tz_convert(NY).tz_localize(None)) != daystr(next_entry):
                errors.append("panel_entry_mismatch")

        decision_before_acceptance = bool(decision <= authoritative)
        if decision_before_acceptance:
            errors.append("decision_precedes_sec_acceptance")

        if is_session and abs(open_gap) <= 30:
            flags.append("within_30_minutes_of_open")
        if is_session and abs(close_gap) <= 30:
            flags.append("within_30_minutes_of_close")
        if cls in ("weekend", "market_holiday"):
            flags.append("accepted_on_nontrading_day")
        if not pd.isna(assigned):
            between = pd.date_range(d, assigned, freq="D")
            if any(x in holidays for x in between):
                flags.append("spans_market_holiday")
            elif any(x.weekday() >= 5 for x in between):
                flags.append("spans_weekend")
            if close_time(assigned)[1]:
                flags.append("early_close_reaction_day")
        if is_session and close_time(d)[1]:
            flags.append("accepted_on_early_close_day")
        if same_day:
            flags.append("multiple_company_filings_same_day")
        if linked_late:
            flags.append("linked_filing_after_decision")
        if linked_unknown:
            flags.append("linked_filing_timestamp_unknown")
        if earlier_announcement:
            flags.append("announcement_date_before_sec_filing")
        if lt.hour < 6:
            flags.append("accepted_before_edgar_0600")
        if (lt.hour, lt.minute) >= (17, 30):
            flags.append("accepted_after_edgar_1730")
        if ev.get("stale"):
            flags.append("marked_stale_and_excluded")

        foreign = bool(company.get("business_foreign"))
        exchanges = company.get("exchanges") or []
        us_exchange = any(x in ("NYSE", "Nasdaq", "NYSE American", "CBOE") for x in exchanges)
        if not us_exchange:
            flags.append("us_listing_not_confirmed")

        # Specific uncertainty, beyond the universal absence of an exact dissemination timestamp.
        specific = []
        if linked_late:
            specific.append("linked filing became available after the decision")
        if linked_unknown:
            specific.append("linked filing timestamp unavailable")
        if earlier_announcement and not ev.get("stale"):
            specific.append("cover indicates an earlier announcement, but event was retained")
        if errors:
            specific.append("recorded timing or metadata mismatch")
        if daystr(delayed60) != daystr(assigned):
            specific.append("a 60-minute dissemination delay would change the reaction day")

        rows.append({
            "company": ev.get("company"), "ticker": ev["ticker"], "event_id": ev["event_id"],
            "accession": acc, "filing_date": ev.get("filing_date"),
            "sec_filing_date": meta.get("filing_date"),
            "sec_acceptance_utc": iso(authoritative),
            "sec_header_acceptance_utc": iso(header_utc),
            "recorded_acceptance_utc": iso(accepted),
            "recorded_sec_public_at": ev.get("sec_public_at"),
            "exact_public_availability_utc": None,
            "public_availability_status": "uncertain: exact dissemination time not recorded",
            "recorded_available_at": ev.get("available_at"),
            "recorded_availability_basis": ev.get("available_basis"),
            "source_timezone": ev.get("source_timezone"),
            "exchange_timezone": NY,
            "acceptance_exchange_local": iso(lt),
            "session_at_acceptance": cls,
            "recorded_session_bucket": ev.get("session_bucket"),
            "minutes_from_open": open_gap, "minutes_from_close": close_gap,
            "assigned_reaction_day": daystr(assigned),
            "expected_reaction_day": daystr(exp_day),
            "assumed_decision_at": iso(decision),
            "next_session_entry_day": daystr(next_entry),
            "recorded_first_open_after_filing": daystr(ev.get("entry_session")),
            "hours_acceptance_to_decision": round((decision - authoritative).total_seconds() / 3600, 3),
            "reaction_day_if_60_min_delay": daystr(delayed60),
            "reaction_day_if_24_hour_delay": daystr(delayed_next),
            "announced_on": announced,
            "stale": bool(ev.get("stale")),
            "other_company_current_reports_same_day": ";".join(same_day),
            "linked_filings_after_decision": ";".join(linked_late),
            "listing_exchanges": ";".join(str(x) for x in exchanges),
            "incorporation": company.get("incorporation"),
            "foreign_business_address": foreign,
            "pipeline_first_seen_utc": seen,
            "pipeline_first_seen_after_decision": bool(utc(seen) > decision) if seen else None,
            "in_panel": in_panel, "evaluated": evaluated,
            "decision_precedes_acceptance": decision_before_acceptance,
            "errors": ";".join(errors), "flags": ";".join(flags),
            "specific_timing_concern": "; ".join(specific),
            "timing_status": "incorrect_or_inconsistent" if errors else (
                "specific_concern" if specific else "session_consistent_publication_time_uncertain"),
            "y_abn_5": float(panel.at[ev["event_id"], "y_abn_5"]) if in_panel else np.nan,
            "ridge_a_trade_pnl_usd": float(base_trades.at[ev["event_id"], "pnl"]) if ev["event_id"] in base_trades.index else np.nan,
        })

    frame = pd.DataFrame(rows)
    known = set(frame.accession)
    for ev in events:
        known.update(ev.get("filing_accessions") or [])
    ledger_rows = []
    for r in ledger.itertuples(index=False):
        m = index.get(r.accession, {})
        ledger_rows.append({
            "accession": r.accession, "pipeline_first_seen_utc": r.first_seen_utc,
            "in_386_event_dataset": r.accession in known,
            "sec_acceptance_utc": m.get("accepted"),
            "sec_filing_date": m.get("filing_date"),
            "interpretation": "Pipeline observation time; not evidence of historical public availability.",
        })
    return frame, pd.DataFrame(ledger_rows), calendar_check
