"""SEC EDGAR access. One request at a time, with a declared user agent."""
import json
import time
from pathlib import Path

import requests

UA = "BonnieJi Research bot contact@localhost"
HEADERS = {"User-Agent": UA, "Accept-Encoding": "gzip, deflate", "Accept": "application/json,text/html"}
CACHE = Path(__file__).resolve().parents[1] / "cache"
PAUSE = 0.15


def get(url, binary=False):
    CACHE.mkdir(exist_ok=True)
    time.sleep(PAUSE)
    r = requests.get(url, headers=HEADERS, timeout=40)
    r.raise_for_status()
    return r.content if binary else r.text


def submissions(cik):
    cik = str(int(cik)).zfill(10)
    path = CACHE / f"sub_{cik}.json"
    if path.exists() and time.time() - path.stat().st_mtime < 6 * 3600:
        return json.loads(path.read_text())
    data = json.loads(get(f"https://data.sec.gov/submissions/CIK{cik}.json"))
    path.write_text(json.dumps(data))
    return data


def recent_filings(cik, forms=("8-K", "10-Q", "10-K")):
    data = submissions(cik)
    rec = data["filings"]["recent"]
    rows = []
    for i, form in enumerate(rec["form"]):
        if form not in forms:
            continue
        rows.append({
            "cik": str(int(cik)),
            "company": data.get("name"),
            "form": form,
            "items": rec.get("items", [""] * len(rec["form"]))[i],
            "filing_date": rec["filingDate"][i],
            "accepted_at": rec.get("acceptanceDateTime", [""] * len(rec["form"]))[i],
            "accession": rec["accessionNumber"][i],
            "primary": rec["primaryDocument"][i],
        })
    return rows


def filing_index(cik, accession):
    acc = accession.replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc}/index.json"
    return json.loads(get(url))


def document_url(cik, accession, name):
    acc = accession.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc}/{name}"


def filing_text(cik, accession, primary):
    """Primary document plus earnings exhibits. Cached on disk."""
    path = CACHE / f"txt_{accession}.txt"
    if path.exists():
        return path.read_text(errors="ignore")
    names = [primary]
    try:
        items = filing_index(cik, accession).get("directory", {}).get("item", [])
    except requests.HTTPError:
        items = []
    for item in items:
        name = item.get("name", "")
        low = name.lower()
        if low.endswith((".htm", ".html", ".txt")) and (
            "ex99" in low or "ex-99" in low or low.startswith("q") and "pr" in low
            or "commentary" in low or "exhibit" in low
        ):
            names.append(name)
    # Also keep exhibit 99 files whose names do not contain ex99.
    for item in items:
        name = item.get("name", "")
        low = name.lower()
        if name not in names and low.endswith((".htm", ".html")) and (
            low.endswith("pr.htm") or "cfocommentary" in low or "earnings" in low
        ):
            names.append(name)
    chunks = []
    for name in names[:6]:
        try:
            chunks.append(get(document_url(cik, accession, name)))
        except requests.HTTPError:
            continue
    text = "\n".join(chunks)
    path.write_text(text)
    return text
