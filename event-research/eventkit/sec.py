"""SEC EDGAR access. One request at a time, with a declared user agent."""
import gzip
import json
import re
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
            "report_date": rec.get("reportDate", [""] * len(rec["form"]))[i],
            "accepted_at": rec.get("acceptanceDateTime", [""] * len(rec["form"]))[i],
            "accession": rec["accessionNumber"][i],
            "primary": rec["primaryDocument"][i],
        })
    return rows


def document_url(cik, accession, name):
    acc = accession.replace("-", "")
    return f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc}/{name}"


def parse_submission(raw):
    """Split a full submission file into its header time and its readable documents.

    Exhibits are chosen by the SEC's own <TYPE> tag. File names are not reliable:
    issuers name press releases almost anything.
    """
    stamp = re.search(r"<ACCEPTANCE-DATETIME>(\d{14})", raw)
    docs = []
    for block in re.findall(r"(?s)<DOCUMENT>(.*?)</DOCUMENT>", raw):
        head = block[:2000]
        kind = re.search(r"<TYPE>([^\n<]+)", head)
        name = re.search(r"<FILENAME>([^\n<]+)", head)
        desc = re.search(r"<DESCRIPTION>([^\n<]+)", head)
        kind = kind.group(1).strip() if kind else ""
        name = name.group(1).strip() if name else ""
        if not (kind.startswith("8-K") or kind.startswith("EX-99")):
            continue
        if not name.lower().endswith((".htm", ".html", ".txt")):
            continue
        body = re.search(r"(?s)<TEXT>(.*?)</TEXT>", block)
        docs.append({
            "type": kind,
            "name": name,
            "description": desc.group(1).strip() if desc else "",
            "html": body.group(1) if body else "",
        })
    return {"accepted_local": stamp.group(1) if stamp else None, "documents": docs}


def filing_documents(cik, accession):
    """Cover page and EX-99 exhibits, plus the acceptance time in the SEC header."""
    folder = CACHE / "filings"
    path = folder / f"{accession}.json.gz"
    if path.exists():
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            return json.load(handle)
    raw = get(document_url(cik, accession, f"{accession}.txt"))
    parsed = parse_submission(raw)
    if not parsed["documents"]:
        raise ValueError(f"no readable documents in {accession}")
    folder.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    with gzip.open(temp, "wt", encoding="utf-8") as handle:
        json.dump(parsed, handle)
    temp.replace(path)
    return parsed


def filing_text(cik, accession, primary=None):
    """Cover page and EX-99 exhibits as one string."""
    return "\n".join(d["html"] for d in filing_documents(cik, accession)["documents"])
