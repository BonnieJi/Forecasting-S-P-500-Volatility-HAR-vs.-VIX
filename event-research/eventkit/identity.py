"""Which filings describe the same underlying event.

Time alone never merges two filings. They must be the same issuer, the same
fiscal period, and the same stage. A pre-announcement and the full results that
follow it are different news about one quarter, so they stay separate and are
linked instead. Anything that cannot be decided is kept and flagged for review.
"""
import re

import pandas as pd

from eventkit import timing
from eventkit.extract import plain

# Only a sanity limit. Same issuer, period and stage are still required.
MAX_SPREAD = pd.Timedelta(days=10)
MIN_OVERLAP = 0.6

MONTHS = "January|February|March|April|May|June|July|August|September|October|November|December"
DATE = rf"(?:{MONTHS})\s+\d{{1,2}}\s*,?\s*20\d{{2}}"
QUARTERS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "1st": 1, "2nd": 2, "3rd": 3, "4th": 4}
QWORD = "first|second|third|fourth|1st|2nd|3rd|4th"


def _date(text):
    return pd.Timestamp(re.sub(r"[\s,]+", " ", text))


def cover_text(documents):
    """The Item 2.02 paragraph, or the whole cover if the heading is missing."""
    text = plain(documents[0]["html"]) if documents else ""
    hits = [m.start() for m in re.finditer(r"(?i)item\s*2\.02", text)]
    if not hits:
        return text[:3000]
    # A table of contents can repeat the heading. The paragraph is the longest section.
    best = ""
    for start in hits:
        stop = re.search(r"(?i)item\s*9\.01|\bsignatures?\b", text[start + 10:])
        part = text[start: start + 10 + stop.start()] if stop else text[start:start + 3000]
        best = max(best, part, key=len)
    return best[:3000]


def exhibits(documents):
    return [(d, plain(d["html"])) for d in documents if d["type"].startswith("EX-99")]


def period_end(text, before):
    """Latest 'ended <date>' in the past 80 days. An older one is a comparison period."""
    recent = lambda days: [d for d in days if pd.Timedelta(0) < before - d < pd.Timedelta(days=80)]
    past = recent(_date(d) for d in re.findall(rf"(?i)\bended\s+({DATE})", text))
    if not past:
        # Tables often print the day once and the year in a separate header row.
        days = re.findall(rf"(?i)\bended\s+((?:{MONTHS})\s+\d{{1,2}})\b", text)
        past = recent(_date(f"{d} {year}") for d in set(days) for year in (before.year, before.year - 1)
                      if not re.search(r"(?i)february\s+29", d))
    return max(past) if past else None


def fiscal_label(text):
    """'2024Q2' from the first explicit quarter-and-year phrase."""
    patterns = [
        (rf"(?i)\b({QWORD})[\s-]+(?:fiscal\s+)?quarter(?:[\s-]+(?:of|and|the|its|our|full|fiscal|year|end))*[\s-]+(20\d{{2}})\b", (1, 2)),
        (rf"(?i)\b(?:fiscal\s+)(?:year\s+)?(20\d{{2}})\s+({QWORD})[\s-]+quarter", (2, 1)),
        (rf"(?i)\b(20\d{{2}})\s+({QWORD})[\s-]+quarter", (2, 1)),
        (r"(?i)\bQ([1-4])\s+(?:FY\s*|fiscal\s+)?(20\d{2})", (1, 2)),
    ]
    hits = []
    for pattern, (q, y) in patterns:
        m = re.search(pattern, text)
        if m:
            quarter = m.group(q).lower()
            hits.append((m.start(), f"{m.group(y)}Q{QUARTERS.get(quarter, quarter)}"))
    return min(hits)[1] if hits else None


def stage(cover, headline):
    """pre_announcement for preliminary numbers and outlook updates, else results."""
    both = f"{cover} {headline}".lower()
    if re.search(r"\bpreliminary\b(?!.{0,20}guidance)|business update|expects? to (?:report|exceed)", both):
        return "pre_announcement"
    if re.search(r"results|earnings|financial (?:position|performance)", headline.lower()):
        return "results"
    if re.search(r"(?:reaffirm|updat|revis|rais|lower)\w*.{0,80}(?:outlook|guidance)", headline.lower()):
        return "pre_announcement"
    if re.search(r"(?:announc|report|releas|issu)\w*.{0,160}(?:results|earnings)", cover.lower()):
        return "results"
    return "unknown"


def role(cover, has_exhibit):
    low = cover.lower()
    if re.search(r"(?:press|news|earnings) release", low) or re.search(r"released its .{0,60}results", low):
        return "press_release"
    if re.search(r"\bslides?\b|presentation|transcript", low):
        return "call_material"
    return "press_release" if has_exhibit else "cover_only"


def announced_on(cover):
    m = re.search(rf"(?i)\bon\s+(?:\w+day,\s+)?({DATE})\s*,?.{{0,200}}?(?:issu|announc|releas|report|held|host)", cover)
    return _date(m.group(1)) if m else None


def call_held_on(cover):
    """The cover says the earnings call had already taken place."""
    m = re.search(rf"(?i)\bon\s+(?:\w+day,\s+)?({DATE})\s*,?.{{0,120}}?\bheld\b.{{0,80}}?\bcall\b", cover)
    return _date(m.group(1)) if m else None


def figures(text):
    """Distinct decimal or thousands-separated numbers. Years and page numbers drop out."""
    return set(re.findall(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d+\.\d+\b", text))


def overlap(a, b):
    small = min(len(a), len(b))
    return len(a & b) / small if small >= 10 else 0.0


def describe(filing, documents):
    """Identity evidence for one filing, read from its own text."""
    cover = cover_text(documents)
    shown = exhibits(documents)
    lead = shown[0][1] if shown else ""
    headline = lead[:600]
    before = timing.to_utc(filing["accepted_at"]).tz_localize(None)
    return {
        "role": role(cover, bool(shown)),
        "stage": stage(cover, headline),
        "period_end": period_end(cover, before) or period_end(lead, before),
        "fiscal_label": fiscal_label(cover) or fiscal_label(headline),
        "announced_on": announced_on(cover),
        "call_held_on": call_held_on(cover),
        "figures": figures(" ".join(text for _, text in shown)),
    }


def same_event(a, b):
    """(same, reason). `a` and `b` are described filings from one issuer."""
    if abs(timing.to_utc(a["accepted_at"]) - timing.to_utc(b["accepted_at"])) > MAX_SPREAD:
        return False, "too far apart"
    if "8-K/A" in (a["form"], b["form"]):
        linked = _same_period(a, b)
        return bool(linked), "amendment"
    if a["stage"] != b["stage"] and "unknown" not in (a["stage"], b["stage"]):
        return False, "different stage"
    period = _same_period(a, b)
    if period is False:
        return False, "different period"
    if period:
        return True, "same period and stage"
    if overlap(a["figures"], b["figures"]) >= MIN_OVERLAP:
        return True, "same reported figures"
    return False, "undecided"


def _same_period(a, b):
    """True, False, or None when the filings give nothing comparable."""
    if a["fiscal_label"] and b["fiscal_label"]:
        if a["fiscal_label"] == b["fiscal_label"]:
            return True
    if a["period_end"] is not None and b["period_end"] is not None:
        return abs((a["period_end"] - b["period_end"]).days) <= 7
    if a["fiscal_label"] and b["fiscal_label"]:
        return False
    return None


def group(filings):
    """Turn described filings into events. Returns (events, decisions).

    The primary filing is the press release, because that is the source document.
    An event is dated by its primary filing, so no field is used before it was filed.
    """
    events, decisions = [], []
    by_issuer = {}
    for filing in sorted(filings, key=lambda f: (f["accepted_at"], f["accession"])):
        by_issuer.setdefault(str(filing["cik"]), []).append(filing)
    for cik, items in by_issuer.items():
        clusters = []
        for filing in items:
            home, review = None, False
            for cluster in clusters:
                checks = [same_event(member, filing) for member in cluster["members"]]
                match = next((why for ok, why in checks if ok), None)
                for member, (ok, why) in zip(cluster["members"], checks):
                    if why != "too far apart":
                        decisions.append({
                            "cik": cik, "ticker": filing.get("ticker"),
                            "first": member["accession"], "second": filing["accession"],
                            "merged": ok, "reason": why,
                        })
                    review = review or why == "undecided"
                if match and home is None:
                    home = cluster
            if home is None:
                clusters.append({"members": [filing], "review": review})
            else:
                home["members"].append(filing)
        events.extend(_event(cik, c) for c in clusters)
    _link_related(events)
    return sorted(events, key=lambda e: (e["accepted_at"], e["event_id"])), decisions


RANK = {"press_release": 0, "call_material": 1, "cover_only": 2}


def _event(cik, cluster):
    members = cluster["members"]
    originals = [m for m in members if m["form"] != "8-K/A"] or members
    primary = min(originals, key=lambda m: (RANK[m["role"]], m["accepted_at"], m["accession"]))
    ends = [m["period_end"] for m in members if m["period_end"] is not None]
    labels = [m["fiscal_label"] for m in members if m["fiscal_label"]]
    end = primary["period_end"] if primary["period_end"] is not None else (ends[0] if ends else None)
    label = primary["fiscal_label"] or (labels[0] if labels else None)
    announced = [m["announced_on"] for m in originals if m["announced_on"] is not None]
    held = [m["call_held_on"] for m in originals if m["call_held_on"] is not None]
    key = str(end.date()) if end is not None else label or primary["accession"]
    stage_name = primary["stage"]
    skip = {"figures", "period_end", "fiscal_label", "announced_on", "call_held_on"}
    return {
        **{k: v for k, v in primary.items() if k not in skip},
        "event_id": f"CIK{int(cik):010d}:{key}:{stage_name}",
        "event_category": "earnings",
        "period_end": end,
        "fiscal_label": label,
        "announced_on": min(announced) if announced else None,
        "call_held_on": min(held) if held else None,
        "first_accepted_at": min(m["accepted_at"] for m in members),
        "filing_accessions": [m["accession"] for m in members],
        "amended_by": [m["accession"] for m in members if m["form"] == "8-K/A" and m is not primary],
        "related_events": [],
        "needs_review": cluster["review"] or stage_name == "unknown",
    }


def _link_related(events):
    """Same issuer and quarter, different stage: separate events, linked both ways."""
    seen = {}
    for event in events:
        # Two undecided filings can share a key. Keep the IDs unique.
        count = seen.get(event["event_id"], 0)
        seen[event["event_id"]] = count + 1
        if count:
            event["event_id"] += f":{count + 1}"
            event["needs_review"] = True
    for a in events:
        for b in events:
            if a is b or a["cik"] != b["cik"] or a["stage"] == b["stage"]:
                continue
            if _same_period(a, b):
                a["related_events"].append(b["event_id"])
