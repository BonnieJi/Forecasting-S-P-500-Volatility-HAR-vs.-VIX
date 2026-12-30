"""Separate SEC acceptance, verified public availability and pipeline first-seen times.

Future publication evidence is appended to a dedicated JSONL ledger. A scheduled
announcement or a date without a clock time cannot establish verified availability.
"""
import sys

sys.dont_write_bytecode = True

import argparse
import fcntl
import json
from datetime import datetime, timezone
from pathlib import Path

from extraction_v2.sources import DATA, ROOT, read_json

LEDGER = DATA / "future_publication_evidence.jsonl"
VERIFIED_KINDS = {"sec_dissemination", "issuer_publication", "newswire_publication", "exchange_publication"}


def parse_time(value):
    if value is None or value == "":
        return None
    if not isinstance(value, str) or "T" not in value:
        raise ValueError(f"Expected a timestamp with date, time and time zone: {value!r}")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError(f"Timestamp needs a time zone: {value!r}")
    return t.astimezone(timezone.utc)


def iso(t):
    return t.isoformat() if t is not None else None


def check_evidence(e):
    required = {"accession", "published_at", "source", "source_kind", "verified", "verification_note"}
    if set(e) != required:
        raise ValueError(f"Publication evidence must contain exactly {sorted(required)}")
    if not e["accession"] or not e["source"] or not e["verification_note"]:
        raise ValueError("Publication evidence requires accession, source and verification note.")
    if e["source_kind"] not in VERIFIED_KINDS:
        raise ValueError(f"Unsupported publication source kind: {e['source_kind']}")
    if e["verified"] is not True:
        raise ValueError("Only verified publication evidence can be recorded.")
    if parse_time(e["published_at"]) is None:
        raise ValueError("Publication time is required.")


def make_record(accession, filing_date=None, sec_acceptance=None, publications=(), first_seen=None):
    accepted = parse_time(sec_acceptance)
    seen = parse_time(first_seen)
    valid = []
    for e in publications:
        check_evidence(e)
        if e["accession"] != accession:
            raise ValueError("Publication evidence belongs to a different accession.")
        valid.append(e)
    earliest = min(valid, key=lambda e: (parse_time(e["published_at"]), e["source"])) if valid else None
    return {
        "accession": accession,
        "sec_filing_date": filing_date or None,
        "sec_acceptance_utc": iso(accepted),
        "verified_public_availability_utc": iso(parse_time(earliest["published_at"])) if earliest else None,
        "verified_public_availability_source": earliest["source"] if earliest else None,
        "public_availability_status": "verified" if earliest else "unknown",
        "pipeline_first_seen_utc": iso(seen),
    }


def read_ledger(path=LEDGER):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as h:
        fcntl.flock(h, fcntl.LOCK_SH)
        return [json.loads(line) for line in h if line.strip()]


def append(entry, path=LEDGER):
    """Append to the new ledger only. Refuse existing project data files."""
    path = Path(path).resolve()
    if ROOT in path.parents and DATA.resolve() not in path.parents:
        raise ValueError("Within the project, write timestamp records only under extraction_v2/data/.")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as h:
        fcntl.flock(h, fcntl.LOCK_EX)
        h.write(json.dumps(entry, ensure_ascii=False) + "\n")


def record_publication(evidence, path=LEDGER):
    check_evidence(evidence)
    append({"type": "publication", **evidence,
            "recorded_at_utc": datetime.now(timezone.utc).isoformat()}, path)


def record_first_seen(accession, observed_at=None, path=LEDGER):
    """Record an actual pipeline observation; never infer it from SEC metadata."""
    observed = parse_time(observed_at) if observed_at else datetime.now(timezone.utc)
    append({"type": "first_seen", "accession": accession, "observed_at_utc": iso(observed)}, path)


def from_ledger(accession, filing_date=None, sec_acceptance=None, path=LEDGER):
    entries = [e for e in read_ledger(path) if e["accession"] == accession]
    pubs = [{k: e[k] for k in ("accession", "published_at", "source", "source_kind", "verified", "verification_note")}
            for e in entries if e["type"] == "publication"]
    seen = [parse_time(e["observed_at_utc"]) for e in entries if e["type"] == "first_seen"]
    return make_record(accession, filing_date, sec_acceptance, pubs, iso(min(seen)) if seen else None)


def historical():
    """Export historical timestamps without filling unknown publication times."""
    import csv

    events = read_json(ROOT / "out" / "events.json")
    with (ROOT / "data" / "first_seen.csv").open(encoding="utf-8", newline="") as h:
        seen = {r["accession"]: r["first_seen_utc"] for r in csv.DictReader(h)}
    out = {}
    for e in events:
        a = e["accession"]
        out[a] = make_record(a, e.get("filing_date"), e.get("accepted_at"), (), seen.get(a))
    return out


def decision_status(record, decision_at):
    """Assess availability without substituting one timestamp for another."""
    decision = parse_time(decision_at)
    public = parse_time(record["verified_public_availability_utc"])
    if public is None:
        return "unknown"
    return "available_before_decision" if public < decision else "not_available_before_decision"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("publication", help="Append verified publication evidence from a JSON file")
    a.add_argument("json_file")
    a = sub.add_parser("first-seen", help="Record that the pipeline observed a filing now")
    a.add_argument("accession")
    a = sub.add_parser("show")
    a.add_argument("accession")
    a.add_argument("--filing-date")
    a.add_argument("--sec-acceptance")
    args = p.parse_args()
    if args.command == "publication":
        record_publication(read_json(args.json_file))
    elif args.command == "first-seen":
        record_first_seen(args.accession)
    else:
        print(json.dumps(from_ledger(args.accession, args.filing_date, args.sec_acceptance), indent=2))


if __name__ == "__main__":
    main()
