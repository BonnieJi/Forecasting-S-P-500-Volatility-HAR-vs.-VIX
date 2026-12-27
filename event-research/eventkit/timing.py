"""When an event was announced, when the SEC had it, and when this pipeline could use it.

Four times are kept apart because they are different facts:

announced_on   Date on the press release. The clock time is not in the filing.
accepted_utc   SEC acceptance. Known to the second.
sec_public_at  When EDGAR released it. Late filings wait for the next business day.
available_at   When this pipeline could act on it. Every trading rule uses this one.
"""
import csv
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

SOURCE_TZ = "America/New_York"
OPEN = pd.Timedelta(hours=9, minutes=30)
CLOSE = pd.Timedelta(hours=16)
EARLY_CLOSE = pd.Timedelta(hours=13)
EDGAR_RELEASE = pd.Timedelta(hours=6)
# Assumed time to download and parse a filing when no live observation exists.
PIPELINE_DELAY = pd.Timedelta(minutes=15)
# A reaction needs some trading after the news before a close can count as one.
MIN_REACTION = pd.Timedelta(minutes=30)

LEDGER = Path(__file__).resolve().parents[1] / "data" / "first_seen.csv"
LEDGER_FIELDS = ["accession", "first_seen_utc"]


def to_utc(when):
    stamp = pd.Timestamp(when)
    return stamp.tz_localize("UTC") if stamp.tzinfo is None else stamp.tz_convert("UTC")


def _local(day, offset):
    """Wall-clock time on a New York date, returned in UTC. Safe across DST."""
    naive = pd.Timestamp(day).normalize() + offset
    return naive.tz_localize(SOURCE_TZ).tz_convert("UTC")


def closes_early(day):
    """NYSE 1:00 pm closes. Only asked about days that were trading sessions."""
    day = pd.Timestamp(day)
    if day.month == 7 and day.day == 3:
        return True
    if day.month == 12 and day.day == 24:
        return True
    return day.month == 11 and day.weekday() == 4 and 23 <= day.day <= 29


def open_at(day):
    return _local(day, OPEN)


def close_at(day):
    return _local(day, EARLY_CLOSE if closes_early(day) else CLOSE)


def read_ledger(path=LEDGER):
    if not Path(path).exists():
        return {}
    with open(path, newline="") as handle:
        return {r["accession"]: r["first_seen_utc"] for r in csv.DictReader(handle)}


def record_first_seen(accessions, now=None, path=LEDGER):
    """Append filings this pipeline has not seen before. Existing rows never change."""
    known = read_ledger(path)
    fresh = [a for a in dict.fromkeys(accessions) if a not in known]
    if not fresh:
        return known
    stamp = (now or datetime.now(timezone.utc)).isoformat()
    path = Path(path)
    new_file = not path.exists()
    with open(path, "a", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS)
        if new_file:
            writer.writeheader()
        for accession in fresh:
            writer.writerow({"accession": accession, "first_seen_utc": stamp})
            known[accession] = stamp
    return known


def sec_public_at(accepted_at, filing_date):
    """EDGAR holds filings accepted after 5:30 pm until the next business day.

    The SEC marks those by giving them a filing date later than the acceptance date.
    """
    accepted = to_utc(accepted_at)
    local_day = accepted.tz_convert(SOURCE_TZ).tz_localize(None).normalize()
    filed = pd.Timestamp(filing_date)
    if filed > local_day:
        return _local(filed, EDGAR_RELEASE)
    return accepted


def filing_times(filing, first_seen=None):
    """Clock fields for one filing. `first_seen` is a live observation, if there is one."""
    accepted = to_utc(filing["accepted_at"])
    public = sec_public_at(accepted, filing["filing_date"])
    if first_seen:
        available, basis = max(to_utc(first_seen), public), "observed"
    else:
        available, basis = public + PIPELINE_DELAY, "assumed"
    return {
        "source_timezone": SOURCE_TZ,
        "accepted_utc": accepted.isoformat(),
        "accepted_local": accepted.tz_convert(SOURCE_TZ).isoformat(),
        "sec_public_at": public.isoformat(),
        "available_at": available.isoformat(),
        "available_basis": basis,
    }


def session_bucket(sessions, when):
    """pre_market, regular, post_market, or closed_day."""
    stamp = to_utc(when)
    day = stamp.tz_convert(SOURCE_TZ).tz_localize(None).normalize()
    if day not in sessions:
        return "closed_day"
    if stamp < open_at(day):
        return "pre_market"
    if stamp < close_at(day):
        return "regular"
    return "post_market"


def _from(sessions, when):
    """Sessions on or after the New York date of `when`."""
    day = to_utc(when).tz_convert(SOURCE_TZ).tz_localize(None).normalize()
    return sessions[sessions >= day]


def next_open(sessions, available_at):
    """First session whose opening auction comes after the information was usable.

    Before the open that is today. During the session it is tomorrow: daily bars
    have no intraday price, so an earlier fill would be invented.
    """
    stamp = to_utc(available_at)
    for day in _from(sessions, stamp):
        if open_at(day) >= stamp:
            return day
    return None


def reaction_session(sessions, available_at):
    """First session with at least MIN_REACTION of trading after the information."""
    stamp = to_utc(available_at)
    for day in _from(sessions, stamp):
        if close_at(day) - stamp >= MIN_REACTION:
            return day
    return None


def sessions_missed(sessions, announced_on, available_at, call_held_on=None):
    """Full sessions that traded on the news before this pipeline had it.

    Only a date is known for the press release, so its own session is not counted.
    If the filing says the earnings call had already happened, that session is
    counted too, because the market had the results by then.
    """
    stamp = to_utc(available_at)
    first = None
    if announced_on is not None and not pd.isna(announced_on):
        first = pd.Timestamp(announced_on) + pd.Timedelta(days=1)
    if call_held_on is not None and not pd.isna(call_held_on):
        held = pd.Timestamp(call_held_on)
        first = held if first is None else min(first, held)
    if first is None:
        return 0
    return int(sum(close_at(day) <= stamp for day in sessions[(sessions >= first)]
                   if day <= stamp.tz_convert(SOURCE_TZ).tz_localize(None)))
