"""Step 1. Choose 40 varied filings and freeze their text.

python -m ingestion.sec_filings select    choose filings, write data/sample_40.csv
python -m ingestion.sec_filings export    write data/raw_filings/ (never overwrites)
python -m ingestion.sec_filings verify    confirm the saved text has not changed

The rule-based labels in out/events.csv are used only to get variety. They can be
wrong, they are not an answer key, and they are never shown to the LLM.
"""
import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache" / "filings"
SAMPLE = ROOT / "data" / "sample_40.csv"
RAW = ROOT / "data" / "raw_filings"

SIZE = 40
MAX_PER_COMPANY = 2
MAX_COMPANIES = 20
# Calendar quarter in which the filing was made.
QUARTERS = ["2024Q2", "2024Q4", "2025Q2", "2025Q3", "2026Q1", "2026Q2"]
# Minimum filings per group. One filing can count toward several groups.
TARGETS = {
    "guidance_lowered_or_mixed": 4,
    "guidance_raised": 8,
    "guidance_maintained": 4,
    "no_guidance_change_found": 12,
    "number_heavy": 12,
    "mostly_words": 12,
    "strong": 12,
    "weak": 12,
    "order_value": 5,
    "pre_announcement": 3,
    **{f"filed_{q}": 5 for q in QUARTERS},
}


def load(accession):
    with gzip.open(CACHE / f"{accession}.json.gz", "rt", encoding="utf-8") as handle:
        return json.load(handle)


# ---------- readable text ----------

def _row(tr):
    cells = [re.sub(r"\s+", " ", c.get_text(" ", strip=True)).strip() for c in tr.find_all(["td", "th"])]
    line = " | ".join(c for c in cells if c)
    # Filing software puts $, ) and % in their own cells.
    line = re.sub(r"([$(]) \| ", r"\1", line)
    return re.sub(r" \| ([)%]+)", r"\1", line)


def to_text(html):
    """Plain text with one line per paragraph and per table row, so columns stay readable."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup.find_all(["script", "style", "ix:header"]):
        tag.decompose()
    for tag in soup.find_all(style=re.compile(r"display:\s*none", re.I)):
        tag.decompose()
    for table in soup.find_all("table"):
        if table.find("table") is None:
            rows = [_row(tr) for tr in table.find_all("tr")]
            table.replace_with("\n" + "\n".join(r for r in rows if r) + "\n")
    for tag in soup.find_all(["p", "div", "li", "br", "tr", "h1", "h2", "h3", "h4", "h5", "h6"]):
        tag.insert_after("\n")
    lines = [re.sub(r"[ \t\xa0]+", " ", x).strip() for x in soup.get_text("").split("\n")]
    return "\n".join(x for x in lines if x)


def filing_text(accession):
    parts = []
    for doc in load(accession)["documents"]:
        parts.append(f"===== DOCUMENT: {doc['type']} ({doc['name']}) =====\n{to_text(doc['html'])}")
    return "\n\n".join(parts) + "\n"


# ---------- choosing ----------

def _groups(events):
    tokens = events.accession.map(lambda a: filing_text(a).split())
    density = tokens.map(lambda t: sum(any(c.isdigit() for c in w) for w in t) / max(len(t), 1))
    low, high = density.quantile([0.30, 0.70])
    guide = events.guidance_direction
    results = events.stage == "results"
    out = {
        "guidance_lowered_or_mixed": guide.isin(["lowered", "mixed"]),
        "guidance_raised": guide == "raised",
        "guidance_maintained": guide == "reaffirmed",
        "no_guidance_change_found": guide.isna(),
        "number_heavy": density >= high,
        "mostly_words": density <= low,
        "strong": results & (events.revenue_yoy_pct >= 0.15) & (events.eps_change > 0),
        "weak": results & ((events.revenue_yoy_pct < 0) | (events.eps_change < 0)),
        "order_value": events.order_value_usd.notna(),
        "pre_announcement": events.stage == "pre_announcement",
        **{f"filed_{q}": events.quarter == q for q in QUARTERS},
    }
    return pd.DataFrame(out), density


def select():
    if SAMPLE.exists():
        sys.exit(f"{SAMPLE} already exists. The sample is frozen; delete the file to choose again.")
    events = pd.read_csv(ROOT / "out" / "events.csv")
    events["quarter"] = pd.PeriodIndex(pd.to_datetime(events.filing_date), freq="Q").astype(str)
    events = events[events.quarter.isin(QUARTERS)].reset_index(drop=True)
    groups, density = _groups(events)
    # Ties are broken by a hash of the filing number, so nobody picks favourites.
    tie = events.accession.map(lambda a: hashlib.sha256(a.encode()).hexdigest())
    have, companies, chosen = {g: 0 for g in TARGETS}, {}, []
    while len(chosen) < SIZE:
        best = None
        for i in events.index.difference(chosen):
            ticker = events.ticker[i]
            if companies.get(ticker, 0) >= MAX_PER_COMPANY:
                continue
            if ticker not in companies and len(companies) >= MAX_COMPANIES:
                continue
            need = sum((TARGETS[g] - have[g]) / TARGETS[g] for g in TARGETS if groups.at[i, g] and have[g] < TARGETS[g])
            rare = groups.at[i, "guidance_lowered_or_mixed"]
            key = (rare, round(need, 6), ticker not in companies, tie[i])
            if best is None or key > best[0]:
                best = (key, i)
        if best is None:
            sys.exit("Ran out of filings that fit the limits.")
        i = best[1]
        chosen.append(i)
        companies[events.ticker[i]] = companies.get(events.ticker[i], 0) + 1
        for g in TARGETS:
            have[g] += int(groups.at[i, g])
    picked = events.loc[chosen]
    sample = pd.DataFrame({
        "accession": picked.accession,
        "ticker": picked.ticker,
        "company": picked.company,
        "cik": picked.cik,
        "filing_date": picked.filing_date,
        "filing_quarter": picked.quarter,
        "period_end": picked.period_end.str[:10],
        "groups": [";".join(g for g in TARGETS if groups.at[i, g] and not g.startswith("filed_")) for i in chosen],
        "number_share": density.loc[chosen].round(3),
        "url": [f"https://www.sec.gov/Archives/edgar/data/{c}/{a.replace('-', '')}/{p}"
                for c, a, p in zip(picked.cik, picked.accession, picked.primary)],
    }).sort_values(["ticker", "filing_date"])
    sample.to_csv(SAMPLE, index=False)
    print(f"{len(sample)} filings, {sample.ticker.nunique()} companies, {sample.filing_quarter.nunique()} quarters")
    for g in TARGETS:
        print(f"  {g:28s} {have[g]:3d}  (target {TARGETS[g]}){'' if have[g] >= TARGETS[g] else '  SHORT'}")


def export():
    """Original HTML and the readable text the LLM sees. Existing files are left alone."""
    RAW.mkdir(parents=True, exist_ok=True)
    sample = pd.read_csv(SAMPLE)
    hashes = []
    for a in sample.accession:
        text_path, html_path = RAW / f"{a}.txt", RAW / f"{a}.original.json.gz"
        if not html_path.exists():
            html_path.write_bytes((CACHE / f"{a}.json.gz").read_bytes())
        if not text_path.exists():
            text_path.write_text(filing_text(a), encoding="utf-8")
        hashes.append(hashlib.sha256(text_path.read_bytes()).hexdigest())
    if "text_sha256" not in sample:
        sample["text_sha256"] = hashes
        sample.to_csv(SAMPLE, index=False)
    print(f"{len(sample)} filings saved in {RAW}")
    verify()


def verify():
    sample = pd.read_csv(SAMPLE)
    changed = [a for a, h in zip(sample.accession, sample.text_sha256)
               if hashlib.sha256((RAW / f"{a}.txt").read_bytes()).hexdigest() != h]
    print("Saved text unchanged." if not changed else f"CHANGED: {changed}")
    return not changed


if __name__ == "__main__":
    {"select": select, "export": export, "verify": verify}[sys.argv[1] if len(sys.argv) > 1 else "select"]()
