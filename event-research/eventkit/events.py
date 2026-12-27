"""The event table. One row per underlying event, with its clock times and its economics."""
import pandas as pd

from eventkit import fundamentals, identity, sec, taxonomy, timing
from eventkit.extract import plain


def collect(universe, start, end):
    """Every results-related 8-K and 8-K/A, described from its own text."""
    filings = []
    for rec in universe.itertuples(index=False):
        for filing in sec.recent_filings(rec.cik, forms=("8-K", "8-K/A")):
            if "2.02" not in str(filing["items"]) or not start <= filing["filing_date"] <= end:
                continue
            documents = sec.filing_documents(rec.cik, filing["accession"])["documents"]
            filing["ticker"] = rec.ticker
            filing.update(identity.describe(filing, documents))
            filings.append(filing)
    return filings


def build(universe, sessions, start="2024-01-01", end="2026-09-30"):
    """(events, merge decisions). `sessions` is the index of NYSE trading days."""
    filings = collect(universe, start, end)
    grouped, decisions = identity.group(filings)
    seen = timing.read_ledger()
    consensus = fundamentals.load_consensus()
    texts = {}
    for event in grouped:
        documents = sec.filing_documents(event["cik"], event["accession"])["documents"]
        event.update(timing.filing_times(event, seen.get(event["accession"])))
        event.update(fundamentals.extract(event, documents, consensus))
        words = fundamentals.shingles(" ".join(plain(d["html"]) for d in documents[1:] or documents))
        earlier = texts.setdefault(event["cik"], [])
        event["event_novelty"] = fundamentals.novelty(words, earlier)
        earlier.append(words)
    fundamentals.add_history(grouped)
    for event in grouped:
        parts = taxonomy.components(event)
        event.update(parts, economic_label=taxonomy.economic_label(parts))
        event.update(place(event, sessions))
    return pd.DataFrame(grouped), pd.DataFrame(decisions)


def place(event, sessions):
    """Where the event falls on the trading calendar."""
    available = event["available_at"]
    missed = timing.sessions_missed(sessions, event["announced_on"], available, event["call_held_on"])
    return {
        "session_bucket": timing.session_bucket(sessions, available),
        "entry_session": timing.next_open(sessions, available),
        "reaction_session": timing.reaction_session(sessions, available),
        "sessions_missed": missed,
        # The market traded on this news before the SEC filing existed.
        "stale": missed > 0,
    }
