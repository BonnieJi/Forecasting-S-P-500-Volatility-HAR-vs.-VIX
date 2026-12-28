"""Step 3. Run an LLM over the frozen filings and save its JSON.

python -m extraction.filing_extractor status          which filings are done
python -m extraction.filing_extractor check ACCESSION  is this JSON well formed?
python -m extraction.filing_extractor run             call the OpenAI API for the ones not done

`run` needs OPENAI_API_KEY, and OPENAI_MODEL if you want a different model. Without a
key, an agent can follow extraction/prompt.md and write the same files. Finished
filings are skipped, so results are never overwritten.

`check` looks only at the shape of the JSON. It does not say whether the facts are
right, so the model gets no hints about its own mistakes.
"""
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

from extraction import extraction_schema as schema

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "data" / "sample_40.csv"
RAW = ROOT / "data" / "raw_filings"
DONE = ROOT / "data" / "extracted_filings"
PROMPT = Path(__file__).with_name("prompt.md")


def sample():
    return pd.read_csv(SAMPLE)


def request_text(row):
    """What the model sees: identifiers and the filing. No rule-based labels."""
    text = (RAW / f"{row.accession}.txt").read_text(encoding="utf-8")
    return (f"accession: {row.accession}\nticker: {row.ticker}\nfiling_date: {row.filing_date}\n\n"
            f"--- FILING TEXT ---\n{text}")


def check(accession):
    path = DONE / f"{accession}.json"
    if not path.exists():
        return ["file not found"]
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        return [f"not valid JSON: {err}"]
    problems = schema.check_shape(record)
    if not problems and record["accession"] != accession:
        problems.append("accession does not match the file name")
    return problems


def status():
    rows = sample()
    state = {a: check(a) for a in rows.accession}
    good = [a for a, p in state.items() if not p]
    print(f"{len(good)} of {len(rows)} extracted and well formed")
    for row in rows.itertuples():
        if state[row.accession]:
            print(f"  {row.ticker:6s}{row.accession}  {'; '.join(state[row.accession])[:160]}")


def run():
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        sys.exit("OPENAI_API_KEY is not set.")
    model = os.environ.get("OPENAI_MODEL", "gpt-4.1-mini")
    DONE.mkdir(parents=True, exist_ok=True)
    for row in sample().itertuples():
        path = DONE / f"{row.accession}.json"
        if path.exists():
            continue
        reply = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={"model": model, "response_format": {"type": "json_object"}, "messages": [
                {"role": "system", "content": PROMPT.read_text(encoding="utf-8")},
                {"role": "user", "content": request_text(row)},
            ]},
            timeout=300,
        )
        reply.raise_for_status()
        path.write_text(json.dumps(json.loads(reply.json()["choices"][0]["message"]["content"]), indent=2, ensure_ascii=False))
        print(row.ticker, row.accession, check(row.accession) or "ok")
        time.sleep(1)
    (DONE / "_run.json").write_text(json.dumps({"model": model, "how": "OpenAI API", "schema": schema.SCHEMA_VERSION}, indent=2))


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "status"
    if command == "check":
        found = check(sys.argv[2])
        print("ok" if not found else "\n".join(found))
    else:
        {"status": status, "run": run}[command]()
