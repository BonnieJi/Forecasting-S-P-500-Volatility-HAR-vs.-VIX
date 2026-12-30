"""Manual review workflow using a separate working copy of the audit sheet."""
import sys

sys.dont_write_bytecode = True

import argparse
import csv
import fcntl
import io
import json
import os
import re
import secrets
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from extraction_v2.sources import DATA, HERE, ROOT, manifest, read_json, sha, write_new

ORIGINAL = ROOT / "data" / "audited_filings" / "audit_sheet.csv"
WORK = DATA / "human_audit" / "working_audit.csv"
FULL = [
    "0000012927-24-000067",  # BA
    "0001652044-26-000012",  # GOOGL
    "0000202058-24-000166",  # LHX
    "0001193125-25-113881",  # MRVL
    "0001375365-26-000013",  # SMCI
]
VERDICTS = [
    "correct", "incorrect_value", "incorrect_unit", "incorrect_period",
    "incorrect_interpretation", "unsupported", "missed_fact", "uncertain",
]
EDITABLE = ["verdict", "correct_value", "comment", "reviewer", "reviewed_at_utc"]


def read_csv(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as h:
        r = csv.DictReader(h)
        return list(r.fieldnames or []), list(r)


def context(text, quote, width=3):
    if not quote:
        return ""
    first = re.split(r"\s*(?:\.\.\.|…)\s*", quote)[0].strip()
    lines = text.splitlines()
    # Match across line breaks by locating a normalized character sequence.
    def norm_map(s):
        chars, idx = [], []
        trans = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-", "|": " "})
        for i, c in enumerate(s):
            c = c.translate(trans).lower()
            if not c.isspace():
                chars.append(c)
                idx.append(i)
        return "".join(chars), idx

    body, idx = norm_map(text)
    needle, _ = norm_map(first)
    if not needle:
        return ""
    pos = body.find(needle)
    if pos < 0:
        return ""
    start, end = idx[pos], idx[pos + len(needle) - 1]
    a = text.count("\n", 0, start)
    b = text.count("\n", 0, end)
    lo, hi = max(0, a - width), min(len(lines), b + width + 1)
    return "\n".join(f"{i + 1}: {lines[i]}" for i in range(lo, hi))


def initialize(path=WORK):
    path = Path(path)
    if path.exists():
        raise FileExistsError(f"{path} already exists; existing review work was preserved.")
    columns, original = read_csv(ORIGINAL)
    m = manifest()
    texts = {a: (ROOT / m["documents"][a]["path"]).read_text(encoding="utf-8") for a in m["filings"]}
    records = {a: read_json(ROOT / "data" / "extracted_filings" / f"{a}.json") for a in m["filings"]}
    _, completeness = read_csv(ROOT / "reports" / "data_quality_audit" / "extraction_completeness_audit.csv")

    extra = [
        "review_id", "review_set", "priority", "priority_reason", "source_filing",
        "unit", "currency", "actual_or_guidance", "source_context",
        "previous_filings", "filing_notes", "reviewer", "reviewed_at_utc",
    ]
    rows = []

    def enrich(base, rid, review_set, priority, reason):
        a = base["accession"]
        d = m["documents"][a]
        row = {c: "" for c in columns}
        row.update(base)
        field = row["field"]
        unit = currency = ""
        rec = records[a]
        try:
            i = int(row.get("item") or 0)
        except ValueError:
            i = 0
        if review_set == "original":
            if field in rec["facts"] and rec["facts"][field]:
                f = rec["facts"][field][i]
                unit, currency = f.get("unit") or "", f.get("currency") or ""
            elif field == "guidance_magnitude" and rec.get("guidance_magnitude"):
                f = rec["guidance_magnitude"][i]
                unit, currency = f.get("unit") or "", f.get("currency") or ""
        if field.endswith("_guidance") or field in ("guidance_direction", "guidance_magnitude"):
            kind = "guidance"
        elif field.endswith("_actual") or field in ("gross_margin_change", "operating_margin_change"):
            kind = "actual"
        elif field in rec["facts"]:
            kind = "orders_or_backlog"
        else:
            kind = ""
        row.update({
            "review_id": rid, "review_set": review_set, "priority": str(priority),
            "priority_reason": reason, "source_filing": d["path"],
            "unit": unit, "currency": currency, "actual_or_guidance": kind,
            "source_context": context(texts[a], row.get("source_text", "").lstrip("'") if row.get("source_text", "").startswith("'") else row.get("source_text", "")),
            "previous_filings": ";".join(m["documents"][p]["path"] for p in reversed(m["filings"][a]["previous"])),
            "filing_notes": rec.get("notes") or "",
            "reviewer": "", "reviewed_at_utc": "",
        })
        rows.append(row)

    for n, r in enumerate(original, 1):
        a = r["accession"]
        if r["field"] == "guidance_direction":
            priority, reason = 1, "Guidance direction: all 40 filings"
        elif a in FULL:
            priority, reason = 2, "Complete-filing review"
        else:
            priority, reason = 3, "Remaining records"
        # Copy any existing human entries exactly; never create a verdict.
        enrich(r, f"original-{n:04d}", "original", priority, reason)

    for a in FULL:
        f = m["filings"][a]
        base = {
            "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a,
            "field": "complete_filing", "item": "0", "extracted": "",
            "description": "Read the entire filing and its exhibits. Record any omitted material fact with Add missed fact. Mark correct only if no material fact is missing.",
            "text_file": m["documents"][a]["path"], "sec_link": m["documents"][a]["url"],
            "verdict": "", "correct_value": "", "comment": "",
        }
        enrich(base, f"complete-{a}", "complete_filing", 2, "Complete-filing review")

    for n, c in enumerate(completeness, 1):
        a = c["accession"]
        f = m["filings"][a]
        base = {
            "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a,
            "field": "completeness:" + c["category"], "item": str(n),
            "extracted": "", "source_text": c["quote"],
            "description": (
                f"Candidate fact from previous AI-assisted review: {c['fact']} "
                f"Previous coverage assessment: {c['status']}; matched field: {c['matched_field'] or 'none'}; "
                f"within original schema: {c['in_schema']}."),
            "text_file": m["documents"][a]["path"], "sec_link": m["documents"][a]["url"],
            "verdict": "", "correct_value": "", "comment": "",
        }
        enrich(base, f"completeness-{n:04d}", "completeness", 2, "Complete-filing review")

    order = {"complete_filing": 0, "original": 1, "completeness": 2}
    rows.sort(key=lambda r: (int(r["priority"]), order[r["review_set"]]))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8-sig", newline="") as h:
        w = csv.DictWriter(h, fieldnames=extra[:5] + columns + extra[5:])
        w.writeheader()
        w.writerows(rows)
    write_new(path.with_suffix(".origin.json"), {
        "original": str(ORIGINAL.relative_to(ROOT)), "original_sha256": sha(ORIGINAL),
        "original_rows": len(original), "working_rows": len(rows),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
    })
    return rows


@contextmanager
def locked(path):
    path = Path(path)
    with path.with_suffix(".lock").open("a") as h:
        fcntl.flock(h, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(h, fcntl.LOCK_UN)


def ensure_working(path):
    path = Path(path).resolve()
    allowed = (DATA / "human_audit").resolve()
    if ROOT in path.parents and allowed not in path.parents:
        raise ValueError("Review changes must be saved under extraction_v2/data/human_audit/.")
    return path


def atomic_write(path, columns, rows):
    path = Path(path)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".audit-", suffix=".csv")
    try:
        with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as h:
            w = csv.DictWriter(h, fieldnames=columns)
            w.writeheader()
            w.writerows(rows)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def log(path, entry):
    with Path(path).with_suffix(".history.jsonl").open("a", encoding="utf-8") as h:
        h.write(json.dumps({"at_utc": datetime.now(timezone.utc).isoformat(), **entry}, ensure_ascii=False) + "\n")


def save_review(path, review_id, values, expected=None):
    path = ensure_working(path)
    with locked(path):
        columns, rows = read_csv(path)
        matches = [r for r in rows if r["review_id"] == review_id]
        if len(matches) != 1:
            raise ValueError("Unknown review record.")
        r = matches[0]
        before = {k: r[k] for k in EDITABLE}
        if expected is not None and before != expected:
            raise ValueError("This record changed since it was opened. Reload it before saving.")
        verdict = str(values.get("verdict", "")).strip()
        reviewer = str(values.get("reviewer", "")).strip()
        if verdict and verdict not in VERDICTS:
            raise ValueError(f"Invalid verdict: {verdict}")
        if not reviewer:
            raise ValueError("Enter the reviewer's name.")
        r["verdict"] = verdict
        r["correct_value"] = str(values.get("correct_value", ""))
        r["comment"] = str(values.get("comment", ""))
        r["reviewer"] = reviewer
        r["reviewed_at_utc"] = datetime.now(timezone.utc).isoformat()
        after = {k: r[k] for k in EDITABLE}
        log(path, {"action": "save", "review_id": review_id, "before": before, "after": after})
        atomic_write(path, columns, rows)
        return r


def add_missed(path, values):
    path = ensure_working(path)
    reviewer = str(values.get("reviewer", "")).strip()
    fact = str(values.get("correct_value", "")).strip()
    if not reviewer or not fact:
        raise ValueError("Enter the reviewer's name and the missed fact.")
    m = manifest()
    a = values.get("accession")
    if a not in m["filings"]:
        raise ValueError("Unknown filing.")
    with locked(path):
        columns, rows = read_csv(path)
        f = m["filings"][a]
        d = m["documents"][a]
        quote = str(values.get("source_text", ""))
        text = (ROOT / d["path"]).read_text(encoding="utf-8")
        rid = "added-" + secrets.token_hex(6)
        r = {c: "" for c in columns}
        r.update({
            "review_id": rid, "review_set": "reviewer_added",
            "priority": "2" if a in FULL else "3", "priority_reason": "Added by reviewer",
            "ticker": f["ticker"], "filing_date": f["filing_date"], "accession": a,
            "field": str(values.get("field", "")).strip() or "other",
            "source_text": quote, "source_context": context(text, quote),
            "source_filing": d["path"], "text_file": d["path"], "sec_link": d["url"],
            "previous_filings": ";".join(m["documents"][p]["path"] for p in reversed(f["previous"])),
            "verdict": "missed_fact", "correct_value": fact,
            "comment": str(values.get("comment", "")), "reviewer": reviewer,
            "reviewed_at_utc": datetime.now(timezone.utc).isoformat(),
        })
        rows.append(r)
        log(path, {"action": "add_missed", "review_id": rid, "after": r})
        atomic_write(path, columns, rows)
        return r


def validate(path=WORK):
    columns, rows = read_csv(path)
    errors, seen = [], set()
    for r in rows:
        rid = r.get("review_id", "")
        if not rid or rid in seen:
            errors.append(f"Missing or duplicate review_id: {rid}")
        seen.add(rid)
        v = r.get("verdict", "").strip()
        if v and v not in VERDICTS:
            errors.append(f"{rid}: invalid verdict {v!r}")
    _, original = read_csv(ORIGINAL)
    by_id = {r["review_id"]: r for r in rows}
    if Path(path).name == WORK.name:
        for n, o in enumerate(original, 1):
            rid = f"original-{n:04d}"
            r = by_id.get(rid)
            if r is None:
                errors.append(f"{rid}: original record missing")
                continue
            for k, v in o.items():
                if k not in ("verdict", "correct_value", "comment") and r.get(k) != v:
                    errors.append(f"{rid}: source column {k} changed")
    return errors


def summary(path=WORK):
    _, rows = read_csv(path)
    groups = {}
    for r in rows:
        g = groups.setdefault(r["priority"], {"total": 0, "reviewed": 0, "verdicts": {}})
        g["total"] += 1
        if r["verdict"]:
            g["reviewed"] += 1
            g["verdicts"][r["verdict"]] = g["verdicts"].get(r["verdict"], 0) + 1
    return {"total": len(rows), "reviewed": sum(bool(r["verdict"]) for r in rows), "by_priority": groups}


def serve(path=WORK, port=8765):
    path = ensure_working(path)
    token = secrets.token_urlsafe(24)
    m = manifest()
    allowed_docs = {d["path"] for d in m["documents"].values()}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def send(self, status, body, content_type="application/json; charset=utf-8", extra=None):
            if not isinstance(body, (bytes, str)):
                body = json.dumps(body, ensure_ascii=False)
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            try:
                if u.path == "/":
                    html = (HERE / "human_audit.html").read_text(encoding="utf-8")
                    self.send(200, html.replace("__TOKEN__", token), "text/html; charset=utf-8")
                elif u.path == "/api/rows":
                    _, rows = read_csv(path)
                    filings = {a: {"ticker": f["ticker"], "filing_date": f["filing_date"]} for a, f in m["filings"].items()}
                    self.send(200, {"rows": rows, "verdicts": VERDICTS, "filings": filings, "summary": summary(path)})
                elif u.path == "/api/source":
                    p = parse_qs(u.query).get("path", [""])[0]
                    if p not in allowed_docs:
                        self.send(404, {"error": "Unknown source document"})
                    else:
                        self.send(200, {"text": (ROOT / p).read_text(encoding="utf-8")})
                elif u.path == "/api/download":
                    self.send(200, path.read_bytes(), "text/csv; charset=utf-8",
                              {"Content-Disposition": f'attachment; filename="{path.name}"'})
                else:
                    self.send(404, {"error": "Not found"})
            except Exception as e:
                self.send(500, {"error": str(e)})

        def do_POST(self):
            if self.headers.get("X-Review-Token") != token:
                self.send(403, {"error": "Invalid review session"})
                return
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if size > 1_000_000:
                    raise ValueError("Request too large")
                data = json.loads(self.rfile.read(size))
                if self.path == "/api/save":
                    r = save_review(path, data["review_id"], data["values"], data.get("expected"))
                elif self.path == "/api/add":
                    r = add_missed(path, data)
                else:
                    self.send(404, {"error": "Not found"})
                    return
                self.send(200, {"row": r, "summary": summary(path)})
            except (ValueError, KeyError) as e:
                self.send(400, {"error": str(e)})

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"Human audit: http://127.0.0.1:{server.server_port}/  ({path})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("command", choices=["init", "serve", "status", "validate"])
    p.add_argument("--file", type=Path, default=WORK)
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args()
    if args.command == "init":
        rows = initialize(ensure_working(args.file))
        print(f"Created {args.file} with {len(rows)} rows.")
    elif args.command == "serve":
        serve(args.file, args.port)
    elif args.command == "status":
        print(json.dumps(summary(args.file), indent=2))
    else:
        errors = validate(args.file)
        print("\n".join(errors) if errors else "Working audit is valid.")
        if errors:
            sys.exit(1)


if __name__ == "__main__":
    main()
