"""Freeze current and earlier source filings for the revised extraction."""
import sys

sys.dont_write_bytecode = True

import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT / "extraction_v2"
DATA = HERE / "data"


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_new(path, content):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as handle:
        if isinstance(content, str):
            handle.write(content)
        else:
            json.dump(content, handle, indent=2, ensure_ascii=False)
            handle.write("\n")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def manifest():
    return read_json(DATA / "sources.json")


def documents(accession):
    m = manifest()
    f = m["filings"][accession]
    out = {}
    for a in [accession] + f["previous"]:
        out[a] = (ROOT / m["documents"][a]["path"]).read_text(encoding="utf-8")
    return out


def build():
    from ingestion.sec_filings import filing_text

    if (DATA / "sources.json").exists():
        raise FileExistsError("Source manifest already exists.")
    sample = pd.read_csv(ROOT / "data" / "sample_40.csv", dtype=str)
    events = read_json(ROOT / "out" / "events.json")
    snapshot = read_json(ROOT / "reports" / "data_quality_audit" / "sec_metadata_snapshot.json")
    sec = {f["accession"]: f for c in snapshot["companies"].values() for f in c["filings"]}
    by_acc = {e["accession"]: e for e in events}
    docs, filings = {}, {}

    def add(e, a):
        if a in docs:
            return
        raw = ROOT / "data" / "raw_filings" / f"{a}.txt"
        if raw.exists():
            path = raw
        else:
            path = DATA / "previous_filings" / f"{a}.txt"
            write_new(path, filing_text(a))
        meta = sec[a]
        docs[a] = {
            "accession": a, "ticker": e["ticker"], "cik": str(int(e["cik"])),
            "filing_date": meta["filing_date"], "sec_acceptance_utc": meta["accepted"],
            "path": str(path.relative_to(ROOT)), "sha256": sha(path),
            "url": f"https://www.sec.gov/Archives/edgar/data/{int(e['cik'])}/{a.replace('-', '')}/{a}-index.htm",
        }

    for s in sample.itertuples():
        cur = by_acc[s.accession]
        add(cur, s.accession)
        cutoff = pd.Timestamp(sec[s.accession]["accepted"])
        previous = []
        for e in events:
            if str(int(e["cik"])) != str(int(cur["cik"])):
                continue
            for a in dict.fromkeys([e["accession"]] + list(e.get("filing_accessions") or [])):
                if a == s.accession or a not in sec:
                    continue
                if pd.Timestamp(sec[a]["accepted"]) < cutoff and (ROOT / "cache" / "filings" / f"{a}.json.gz").exists():
                    previous.append((pd.Timestamp(sec[a]["accepted"]), a, e))
        previous.sort(key=lambda x: (x[0], x[1]))
        ids = []
        for _, a, e in previous:
            add(e, a)
            if a not in ids:
                ids.append(a)
        filings[s.accession] = {
            "accession": s.accession, "ticker": s.ticker, "company": s.company,
            "filing_date": s.filing_date, "previous": ids,
        }
    write_new(DATA / "sources.json", {"filings": filings, "documents": docs})
    print(f"{len(filings)} current filings; {len(docs)} unique source documents")


if __name__ == "__main__":
    build()
