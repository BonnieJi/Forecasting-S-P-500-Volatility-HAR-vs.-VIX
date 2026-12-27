"""Check the numbers read from press releases against the SEC's XBRL data.

XBRL comes from the later 10-Q or 10-K. It is used here to measure accuracy and
never as a feature, because it was not public when the event happened.
"""
import gzip
import json

import pandas as pd

from eventkit import sec

REVENUE = [
    "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet",
]
TAGS = REVENUE + ["GrossProfit", "OperatingIncomeLoss", "EarningsPerShareDiluted"]


def facts(cik):
    path = sec.CACHE / "facts" / f"{int(cik)}.json.gz"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(sec.get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json"))
        gaap = data["facts"].get("us-gaap", {})
        with gzip.open(path, "wt") as handle:
            json.dump({t: gaap[t]["units"] for t in TAGS if t in gaap}, handle)
    with gzip.open(path, "rt") as handle:
        return json.load(handle)


def quarter_value(units, end, additive=True):
    """First-filed value for the quarter ending near `end`. Fourth quarters are full year less nine months."""
    rows = pd.DataFrame([x for values in units.values() for x in values if "start" in x])
    if rows.empty:
        return None
    rows["start"], rows["end"] = pd.to_datetime(rows["start"]), pd.to_datetime(rows["end"])
    rows["days"] = (rows["end"] - rows["start"]).dt.days
    near = rows[(rows["end"] - end).abs() <= pd.Timedelta(days=7)].sort_values("filed")
    quarter = near[near.days.between(80, 100)]
    if len(quarter):
        return float(quarter.iloc[0].val)
    year = near[near.days.between(350, 380)]
    if len(year) and additive:
        nine = rows[(rows["start"] == year.iloc[0]["start"]) & rows.days.between(255, 290)]
        if len(nine):
            return float(year.iloc[0].val - nine.iloc[0].val)
    return None


def run(events):
    """Agreement rate per field, and the list of disagreements to read by hand."""
    checks, misses = {}, []
    cache = {}
    for ev in events[(events.stage == "results") & events.period_end.notna()].itertuples(index=False):
        book = cache.setdefault(ev.cik, facts(ev.cik))
        pick = lambda tags, additive=True: [
            v for t in tags if t in book for v in [quarter_value(book[t], ev.period_end, additive)] if v is not None]
        revenue = pick(REVENUE)
        share = lambda tag: [v / r for v in pick([tag]) for r in revenue if r]
        for field, truth, slack in (
            ("revenue_usd", revenue, lambda v: abs(v) * 0.002 + 1e6),
            ("eps_diluted", pick(["EarningsPerShareDiluted"], False), lambda v: 0.0051),
            ("gross_margin", share("GrossProfit"), lambda v: 0.002),
            ("operating_margin", share("OperatingIncomeLoss"), lambda v: 0.002),
        ):
            value = getattr(ev, field)
            if value is None or pd.isna(value) or not truth:
                continue
            good = any(abs(value - t) <= slack(t) for t in truth)
            checks.setdefault(field, []).append(good)
            if not good:
                misses.append({"ticker": ev.ticker, "accession": ev.accession, "field": field,
                               "press_release": value, "xbrl": truth[0]})
    return {
        "agreement": {k: {"checked": len(v), "agree": sum(v), "rate": round(sum(v) / len(v), 4)} for k, v in checks.items()},
        "disagreements": misses,
        "note": "XBRL can differ honestly: later restatements, stock splits, and continuing versus total EPS.",
    }
