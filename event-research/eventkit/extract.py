"""Structured event extraction. Rules first. An optional model may fill the same fields.
Neither path is allowed to return a trade side.
"""
import json
import os
import re
from html import unescape

from eventkit import taxonomy

# Periodic reports are full of standing risk language. Current events are taken from 8-Ks.
EVENT_RULES = [
    ("guidance", [r"business outlook", r"\bguidance\b", r"revenue is expected", r"expects .{0,40}revenue", r"reaffirm", r"we expect"]),
    ("earnings", [r"quarter ended", r"reports .{0,30}quarter", r"reported revenue", r"announces .{0,40}results"]),
    ("capex", [r"capital expenditures? guidance", r"capital expenditures? of", r"\bcapex\b", r"data[- ]center (spend|investment|capacity)", r"accelerated capital expenditures"]),
    ("contract", [r"contract awarded", r"awarded a contract", r"definitive agreement", r"purchase order"]),
    ("export_control", [r"new export (control|restriction)", r"export license (denied|revoked|required)", r"added to the entity list"]),
    ("disruption", [r"\bshortage\b", r"plant shutdown", r"factory fire", r"supply constraint", r"force majeure"]),
]

POS = ["raise", "raised", "increase", "increased", "record", "above", "strong demand", "up "]
NEG = ["cut", "lowered", "decline", "shortage", "delay", "below", "weak", "restrict"]

PASS_THROUGH = [
    "event_id", "filing_accessions", "source_timezone", "accepted_utc", "accepted_local",
    "sec_public_at", "available_at", "available_basis",
]
SKIP_ITEMS = {"5.02", "5.07", "9.01"}


def plain(html):
    text = re.sub(r"(?is)<script.*?>.*?</script>", " ", html)
    text = re.sub(r"(?is)<style.*?>.*?</style>", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = unescape(text).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text).strip()


BOILERPLATE = [
    "forward-looking statements",
    "non-gaap measures have limitations",
    "non-gaap measures and reconciliations",
    "use of non-gaap",
    "reconcile our gaap",
    "gaap to non-gaap",
    "does not incorporate the impact",
    "webcast",
    "risk factor",
    "safe harbor",
    "may be different from",
    "substitute for analysis",
]


def _near_duplicate(chunk, found):
    words = set(chunk.lower().split())
    for prior in found:
        other = set(prior.lower().split())
        if not words or not other:
            continue
        if len(words & other) / min(len(words), len(other)) > 0.7:
            return True
    return False


def windows(text, patterns, width=280):
    """Pull short passages around the catalyst, starting on a whole word."""
    low = text.lower()
    found = []
    for pattern in patterns:
        for match in re.finditer(pattern, low):
            start = match.start()
            for _ in range(12):
                prev = text.rfind(" ", 0, max(0, start - 1))
                if prev < 0 or match.start() - (prev + 1) > 70:
                    break
                start = prev + 1
            lead = text[start:match.start()]
            if lead and sum(ch.isdigit() or ch in "%$" for ch in lead) > len(lead) * 0.2:
                start = match.start()
            end = min(len(text), match.end() + width - 70)
            if end < len(text):
                stop = text.rfind(" ", match.end(), end)
                if stop > match.end():
                    end = stop
            chunk = text[start:end].strip(" ,;:")
            chunk_low = chunk.lower()
            if any(b in chunk_low for b in BOILERPLATE):
                continue
            if chunk and chunk not in found and not _near_duplicate(chunk, found):
                found.append(chunk)
            if len(found) == 3:
                return found
    return found


def tone(text):
    low = text.lower()
    pos_words = ["raised", "increase", "increased", "record", "exceeding", "exceeded", "beat", "beating", "growth", "reaffirm", "reaffirms", "strong demand"]
    neg_words = ["cut", "lowered", "decline", "shortage", "delay", "weak", "restrict", "shortfall"]
    pos = sum(len(re.findall(r"\b" + re.escape(w) + r"\b", low)) for w in pos_words)
    neg = sum(len(re.findall(r"\b" + re.escape(w) + r"\b", low)) for w in neg_words)
    if pos > neg:
        return "positive"
    if neg > pos:
        return "negative"
    return "mixed"


def rule_extract(filing, text, prior_types):
    if filing.get("form") != "8-K":
        return None
    items = {x.strip() for x in str(filing.get("items") or "").split(",") if x.strip()}
    if items and items <= SKIP_ITEMS:
        return None
    body = plain(text)
    low = body.lower()
    found = []
    for kind, patterns in EVENT_RULES:
        if any(re.search(p, low) for p in patterns):
            found.append(kind)
    if "2.02" in items and "earnings" not in found:
        found.append("earnings")
    if not found:
        return None
    # A current restriction beats a results label. Otherwise keep the outlook.
    order = ["export_control", "disruption", "guidance", "capex", "contract", "earnings"]
    kind = next(k for k in order if k in found)
    quotes = windows(body, dict(EVENT_RULES)[kind])
    if not quotes:
        return None
    novelty = "repeat" if kind in prior_types else "new"
    return {
        "event_type": kind,
        "taxonomy": taxonomy.label(kind),
        "also": [k for k in found if k != kind],
        "tone": tone(" ".join(quotes)),
        "novelty": novelty,
        "magnitude": None,
        "evidence": quotes,
        "extractor": "rules",
    }


def llm_extract(filing, text):
    """Optional. Returns structured fields only, or None if no key or the call fails."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    import urllib.request
    prompt = (
        "Extract one event from this SEC filing. Return JSON only with keys "
        "event_type, taxonomy, tone, novelty, magnitude, evidence. "
        "event_type must be one of guidance, earnings, capex, contract, export_control, disruption. "
        "taxonomy must be one of earnings_release, guidance_update, order_or_contract, "
        "capex_change, export_control, supply_disruption, other. "
        "magnitude is a short factual phrase or null. "
        "Do not include buy, sell, long, short, or a price target.\n\n"
        + plain(text)[:12000]
    )
    body = json.dumps({
        "model": os.environ.get("OPENAI_MODEL", "gpt-4.1-mini"),
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
    }).encode()
    req = urllib.request.Request(
        "https://api.openai.com/v1/chat/completions",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=40) as resp:
            payload = json.loads(resp.read().decode())
        content = payload["choices"][0]["message"]["content"]
        content = content.strip().removeprefix("```json").removesuffix("```").strip()
        data = json.loads(content)
    except Exception:
        return None
    banned = json.dumps(data).lower()
    if any(w in banned for w in ["buy", "sell", "long", "short"]):
        return None
    if data.get("event_type") not in {k for k, _ in EVENT_RULES}:
        return None
    if data.get("taxonomy") not in taxonomy.ALLOWED:
        data["taxonomy"] = taxonomy.label(data["event_type"])
    data["extractor"] = "llm"
    data.setdefault("evidence", [])
    data.setdefault("also", [])
    data.setdefault("magnitude", None)
    return data


def extract(filing, text, prior_types):
    ruled = rule_extract(filing, text, prior_types)
    modeled = llm_extract(filing, text) if ruled else None
    event = modeled or ruled
    if not event:
        return None
    event.update({
        "ticker": filing["ticker"],
        "company": filing["company"],
        "form": filing["form"],
        "items": filing.get("items") or "",
        "accepted_at": filing["accepted_at"],
        "filing_date": filing["filing_date"],
        "accession": filing["accession"],
        "url": filing["url"],
        **{k: filing[k] for k in PASS_THROUGH if k in filing},
    })
    return event
