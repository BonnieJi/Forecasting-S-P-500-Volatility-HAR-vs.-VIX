"""Scan recent filings, evaluate past earnings reactions, or serve the research view.
python run.py scan
python run.py evaluate
python run.py model
python run.py compare
python run.py serve
"""
import json
import sys
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import pandas as pd

from eventkit import compare, extract, graph, market, rank, regress, sec, study

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
LOOKBACK_DAYS = 15


def universe():
    return pd.read_csv(ROOT / "data" / "universe.csv")


def scan():
    uni = universe()
    edges = graph.load(ROOT / "data" / "relationships.csv")
    prices = market.load_prices(uni.ticker.tolist())
    summary_path = OUT / "study.json"
    summary = json.loads(summary_path.read_text()) if summary_path.exists() else {"n": 0, "median_abs_abnormal": 0.03}
    cutoff = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)
    events, exposures, rows = [], [], []
    for rec in uni.itertuples(index=False):
        filings = sorted(sec.recent_filings(rec.cik, forms=("8-K",)), key=lambda f: f["accepted_at"])
        prior = []
        for filing in filings:
            accepted = pd.Timestamp(filing["accepted_at"])
            if accepted.tzinfo is None:
                accepted = accepted.tz_localize("UTC")
            if accepted < cutoff:
                continue
            filing["ticker"] = rec.ticker
            filing["url"] = sec.document_url(rec.cik, filing["accession"], filing["primary"])
            text = sec.filing_text(rec.cik, filing["accession"], filing["primary"])
            event = extract.extract(filing, text, prior)
            if not event:
                continue
            prior.append(event["event_type"])
            events.append(event)
            hops, rivals = graph.propagate(event, edges, filing["filing_date"])
            for hop in hops:
                exposures.append({**hop, "event": event["accession"], "competitors_noted": rivals})
                rows.append(rank.assess(hop, event, prices, summary, filing["filing_date"]))
    ranked = rank.rank(rows)
    OUT.mkdir(exist_ok=True)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "paper_only": True,
        "lookback_days": LOOKBACK_DAYS,
        "study": summary,
        "events": events,
        "candidates": ranked.to_dict(orient="records") if len(ranked) else [],
        "notes": [
            "The extractor records events. It does not choose trades.",
            "Suppliers are taken only from relationships valid on the filing date.",
            "Prices are Yahoo Finance and are not a point-in-time institutional tape.",
            "Biotech is excluded.",
        ],
    }
    (OUT / "latest.json").write_text(json.dumps(payload, indent=2, default=str))
    if len(ranked):
        ranked.drop(columns=["evidence"]).to_csv(OUT / "candidates.csv", index=False)
    print(f"{len(events)} events, {int(ranked.tradable.sum()) if len(ranked) else 0} research candidates")
    if len(ranked):
        show = ranked[ranked.tradable][["ticker", "event_ticker", "event_type", "hop", "side", "expected_abnormal", "confidence", "score"]]
        print(show.head(15).to_string(index=False) if len(show) else "No name cleared the risk checks.")
    return payload


def evaluate():
    uni = universe()
    prices = market.load_prices(uni.ticker.tolist(), start="2023-06-01")
    events = study.earnings_events(uni)
    measured = study.measure(events, prices)
    summary5 = study.summarize(measured, 5)
    summary20 = study.summarize(measured, 20)
    OUT.mkdir(exist_ok=True)
    measured.to_csv(OUT / "earnings_study.csv", index=False)
    payload = {
        "study_5d": summary5,
        "study_20d": summary20,
        "n_events": int(len(events)),
        "caveat": "Current universe, Yahoo prices, no delisted names, next-open entry after the SEC acceptance time. Not a tradable backtest.",
    }
    (OUT / "study.json").write_text(json.dumps(summary5, indent=2))
    (OUT / "evaluate.json").write_text(json.dumps(payload, indent=2))
    print(json.dumps(payload, indent=2))
    return payload


def model():
    uni = universe()
    prices = market.load_prices(uni.ticker.tolist(), start="2023-06-01")
    events = study.earnings_events(uni)
    result = regress.run(events, prices, uni)
    panel = result.pop("panel")
    OUT.mkdir(exist_ok=True)
    panel.to_csv(OUT / "method_a_panel.csv", index=False)
    (OUT / "method_a.json").write_text(json.dumps(result, indent=2, default=str))
    print(json.dumps({
        "n_panel": result["n_panel"],
        "full_n": result["full_sample"].get("n"),
        "full_r2": result["full_sample"].get("r2"),
        "test": result["test_forecast"],
        "coefficients": result["full_sample"].get("coefficients"),
    }, indent=2))
    return result


def compare_strategies():
    uni = universe()
    prices = market.load_prices(uni.ticker.tolist(), start="2023-06-01")
    events = study.earnings_events(uni)
    result = compare.run(events, prices, uni)
    OUT.mkdir(exist_ok=True)
    slim = dict(result)
    slim["strategies"] = {
        name: {k: v for k, v in block.items() if k != "trades"}
        for name, block in result["strategies"].items()
    }
    (OUT / "compare.json").write_text(json.dumps(slim, indent=2, default=str))
    summary = {
        name: block["metrics"]
        for name, block in result["strategies"].items()
    }
    print(json.dumps({
        "n_decisions": result["n_decisions"],
        "same_events": result["same_events"],
        "metrics": summary,
        "always_long": result["always_long"]["metrics"],
        "median_capacity_5pct_adv": result["median_capacity_5pct_adv"],
    }, indent=2))
    return result


def serve():
    OUT.mkdir(exist_ok=True)
    if not (OUT / "latest.json").exists():
        scan()
    class Handler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
    print("Research view: http://127.0.0.1:8765/web/")
    server.serve_forever()


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scan"
    {"scan": scan, "evaluate": evaluate, "model": model, "compare": compare_strategies, "serve": serve}[cmd]()
