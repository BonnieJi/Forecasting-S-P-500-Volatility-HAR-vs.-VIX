"""Prepare, run and finalize revised extraction without changing historical results."""
import sys

sys.dont_write_bytecode = True

import argparse
import json
import os
from pathlib import Path

from extraction_v2 import guidance, schema, timestamps
from extraction_v2.sources import DATA, HERE, ROOT, documents, manifest, read_json, sha, write_new


def request_text(accession, kind):
    m = manifest()
    f = m["filings"][accession]
    docs = documents(accession)
    parts = []
    for a in reversed(f["previous"]):
        d = m["documents"][a]
        parts.append(f"--- EARLIER FILING: {a}; SEC accepted {d['sec_acceptance_utc']} ---\n{docs[a]}")
    parts.append(f"--- CURRENT FILING: {accession}; ticker {f['ticker']}; filing date {f['filing_date']} ---\n{docs[accession]}")
    prompt = (HERE / f"{kind}_prompt.md").read_text(encoding="utf-8")
    return prompt, "\n\n".join(parts)


def verify_sources():
    m = manifest()
    import pandas as pd
    errors = []
    for a, d in m["documents"].items():
        if sha(ROOT / d["path"]) != d["sha256"]:
            errors.append(f"Source changed: {a}")
    for a, f in m["filings"].items():
        cur = m["documents"][a]
        for p in f["previous"]:
            prev = m["documents"][p]
            if prev["cik"] != cur["cik"] or pd.Timestamp(prev["sec_acceptance_utc"]) >= pd.Timestamp(cur["sec_acceptance_utc"]):
                errors.append(f"Ineligible previous filing {p} for {a}")
    return errors


def assemble(accession, g, q, times):
    docs = documents(accession)
    final_g = guidance.finalize(g, docs)
    if g["accession"] != accession:
        raise ValueError("Guidance accession mismatch")
    if q is not None:
        errors = schema.check_qualitative(q, docs)
        if q.get("accession") != accession:
            errors.append("Qualitative accession mismatch")
        if errors:
            raise ValueError("\n".join(errors))
    old = read_json(ROOT / "data" / "extracted_filings" / f"{accession}.json")
    return {
        "schema_version": schema.VERSION,
        "accession": accession,
        "numeric_facts": old["facts"],
        "guidance": final_g["guidance"],
        "qualitative": q["qualitative"] if q is not None else None,
        "timestamps": times,
        "human_validation": "pending",
    }


def import_results(folder):
    folder = Path(folder)
    m = manifest()
    errors = verify_sources()
    prepared = {}
    historical = timestamps.historical()
    for a in m["filings"]:
        gp = folder / f"guidance_{a}.json"
        qp = folder / f"qualitative_{a}.json"
        if not gp.exists():
            errors.append(f"Missing guidance: {a}")
            continue
        try:
            g = read_json(gp)
            q = read_json(qp) if qp.exists() else None
            prepared[a] = (g, q, assemble(a, g, q, historical[a]))
        except (ValueError, KeyError, TypeError) as e:
            errors.append(f"{a}: {e}")
    if errors:
        raise ValueError("\n".join(errors))
    out = DATA / "proposed"
    if out.exists():
        raise FileExistsError(f"{out} already exists.")
    for a, (g, q, final) in prepared.items():
        write_new(out / "input" / f"{a}.guidance.json", g)
        if q is not None:
            write_new(out / "input" / f"{a}.qualitative.json", q)
        write_new(out / f"{a}.json", final)
    write_new(out / "_run.json", {
        "method": "AI agents following the version 2 prompts; deterministic finalization",
        "guidance_prompt_sha256": sha(HERE / "guidance_prompt.md"),
        "qualitative_prompt_sha256": sha(HERE / "qualitative_prompt.md"),
        "filings": len(prepared),
        "qualitative_filings": sum(q is not None for _, q, _ in prepared.values()),
        "human_validation": "pending",
    })
    print(f"Saved {len(prepared)} proposed extractions.")


def run_api(accession, kind, output):
    """Optional API runner for a filing in the source manifest."""
    import requests

    output = Path(output).resolve()
    if ROOT in output.parents and DATA.resolve() not in output.parents:
        raise ValueError("Save new extraction output under extraction_v2/data/.")
    if output.exists():
        raise FileExistsError(output)
    key = os.environ.get("OPENAI_API_KEY")
    model = os.environ.get("OPENAI_MODEL")
    if not key or not model:
        raise ValueError("Set OPENAI_API_KEY and OPENAI_MODEL to run the API extractor.")
    prompt, user = request_text(accession, kind)
    response = requests.post(
        "https://api.openai.com/v1/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": model, "response_format": {"type": "json_object"},
              "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": user}]},
        timeout=300,
    )
    response.raise_for_status()
    rec = json.loads(response.json()["choices"][0]["message"]["content"])
    if rec.get("accession") != accession:
        raise ValueError("Returned accession mismatch.")
    docs = documents(accession)
    if kind == "guidance":
        result = guidance.finalize(rec, docs)
    else:
        errors = schema.check_qualitative(rec, docs)
        if errors:
            raise ValueError("\n".join(errors))
        result = rec
    write_new(output, result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    a = sub.add_parser("import")
    a.add_argument("folder", type=Path)
    for name in ("request", "run"):
        a = sub.add_parser(name)
        a.add_argument("accession")
        a.add_argument("kind", choices=["guidance", "qualitative"])
        a.add_argument("--output", type=Path, required=True)
    sub.add_parser("verify")
    args = p.parse_args()
    if args.command == "import":
        import_results(args.folder)
    elif args.command == "verify":
        errors = verify_sources()
        print("\n".join(errors) if errors else "Sources and chronological eligibility verified.")
        if errors:
            sys.exit(1)
    elif args.command == "run":
        run_api(args.accession, args.kind, args.output)
    else:
        output = args.output.resolve()
        if ROOT in output.parents and DATA.resolve() not in output.parents:
            raise ValueError("Save requests under extraction_v2/data/.")
        prompt, user = request_text(args.accession, args.kind)
        write_new(output, prompt + "\n\n" + user)


if __name__ == "__main__":
    main()
