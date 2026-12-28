"""Step 2. The fixed shape of every extraction, and the checks code can do alone.

check_shape    Is the JSON complete and well formed?
check_content  Is each quote really in the filing, and is each number in its quote?
"""
import re

SCHEMA_VERSION = "1.0"

MONEY = {"one", "thousand", "million", "billion"}
# field -> units allowed. Every field is null or a list of facts.
FIELDS = {
    "revenue_actual": MONEY,
    "revenue_guidance": MONEY | {"percent"},
    "eps_actual": {"per_share"},
    "eps_guidance": {"per_share", "percent"},
    "gross_margin_actual": {"percent"},
    "gross_margin_change": {"percentage_points", "basis_points"},
    "operating_margin_actual": {"percent"},
    "operating_margin_change": {"percentage_points", "basis_points"},
    "contract_order_value": MONEY,
    "backlog": MONEY,
    "backlog_change": {"percent"} | MONEY,
}
GUIDANCE_FIELDS = {"revenue_guidance", "eps_guidance"}
CURRENCY_UNITS = MONEY | {"per_share"}
FACT_KEYS = {"value", "low", "high", "unit", "currency", "period", "basis", "comparison",
             "description", "source_text", "extraction_type"}
CHANGE_KEYS = {"metric", "period", "previous_low", "previous_high", "new_low", "new_high",
               "unit", "currency", "source_text", "extraction_type"}

EXTRACTION = {"explicit", "calculated", "inferred"}
BASIS = {"GAAP", "non-GAAP", None}
COMPARISON = {"yoy", "qoq", None}
EVENTS = {"earnings_release", "preliminary_results", "guidance_update", "other"}
DIRECTION = {"raised", "maintained", "lowered", "withdrawn", "mixed", "unclear", "not_disclosed"}
NOVELTY = {"new", "repeated", "unclear"}
CONFIDENCE = {"high", "medium", "low"}
TOP = {"accession", "ticker", "company", "filing_date", "reporting_period", "event_category", "facts",
       "guidance_direction", "guidance_magnitude", "novelty", "extraction_confidence", "notes"}


def _is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def facts(record):
    """(field, position, fact) for every extracted number."""
    for field in FIELDS:
        for i, fact in enumerate((record.get("facts") or {}).get(field) or []):
            yield field, i, fact


def check_shape(record):
    if not isinstance(record, dict):
        return ["top level is not an object"]
    bad = []
    if set(record) != TOP:
        bad.append(f"top-level keys: missing {sorted(TOP - set(record))}, extra {sorted(set(record) - TOP)}")
        return bad
    if not isinstance(record["facts"], dict) or set(record["facts"]) != set(FIELDS):
        return bad + ["facts must hold exactly: " + ", ".join(FIELDS)]
    for name, allowed in (("event_category", EVENTS), ("guidance_direction", DIRECTION), ("novelty", NOVELTY)):
        block = record[name]
        if not isinstance(block, dict) or block.get("value") not in allowed or "source_text" not in block:
            bad.append(f"{name} needs source_text and a value from {sorted(allowed)}")
    period = record["reporting_period"]
    if not isinstance(period, dict) or not {"value", "period_end", "source_text"} <= set(period):
        bad.append("reporting_period needs value, period_end, source_text")
    if record["extraction_confidence"] not in CONFIDENCE:
        bad.append("extraction_confidence must be high, medium or low")
    for field, units in FIELDS.items():
        items = record["facts"][field]
        if items is None:
            continue
        if not isinstance(items, list) or not items:
            bad.append(f"{field} must be null or a non-empty list")
            continue
        for i, f in enumerate(items):
            where = f"{field}[{i}]"
            if not isinstance(f, dict) or set(f) != FACT_KEYS:
                bad.append(f"{where} must have exactly these keys: {sorted(FACT_KEYS)}")
                continue
            numbers = [f[k] for k in ("value", "low", "high") if f[k] is not None]
            if not numbers or not all(_is_number(n) for n in numbers):
                bad.append(f"{where} needs numeric value, or low and high")
            if field not in GUIDANCE_FIELDS and f["value"] is None:
                bad.append(f"{where} needs a value")
            if f["unit"] not in units:
                bad.append(f"{where} unit must be one of {sorted(units)}")
            if f["unit"] in CURRENCY_UNITS and not f["currency"]:
                bad.append(f"{where} needs a currency")
            if f["basis"] not in BASIS or f["comparison"] not in COMPARISON:
                bad.append(f"{where} has an unknown basis or comparison")
            if f["extraction_type"] not in EXTRACTION:
                bad.append(f"{where} extraction_type must be one of {sorted(EXTRACTION)}")
            if not f["source_text"] or not f["period"]:
                bad.append(f"{where} needs source_text and period")
    changes = record["guidance_magnitude"]
    if changes is not None:
        if not isinstance(changes, list) or not changes:
            bad.append("guidance_magnitude must be null or a non-empty list")
        else:
            for i, c in enumerate(changes):
                if not isinstance(c, dict) or set(c) != CHANGE_KEYS:
                    bad.append(f"guidance_magnitude[{i}] must have exactly these keys: {sorted(CHANGE_KEYS)}")
    return bad


# ---------- content ----------

def squash(text):
    """Ignore spacing, table bars and quote or dash style. Keep every letter and digit."""
    text = text.translate(str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-", "|": " "}))
    return re.sub(r"\s+", "", text).lower()


def quoted(source, squashed_filing):
    """True if every piece of the quote is in the filing. ' ... ' may join pieces."""
    pieces = [squash(p) for p in re.split(r"\s*(?:\.\.\.|…)\s*", source or "")]
    pieces = [p for p in pieces if p]
    return bool(pieces) and all(p in squashed_filing for p in pieces)


def numbers_in(text):
    return {float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?|\.\d+", text or "") if x.strip(",")}


def _printed(value, text):
    if value == 0 and re.search(r"(?i)\b(?:flat|unchanged)\b", text or ""):
        return True
    return any(abs(abs(value) - n) < 1e-9 for n in numbers_in(text))


def check_content(record, filing_text):
    """[(field, position, problem)] for anything the filing does not back up."""
    body, out = squash(filing_text), []
    for field, i, f in facts(record):
        if not quoted(f["source_text"], body):
            out.append((field, i, "quote not found in filing"))
        shown = [f[k] for k in ("value", "low", "high") if f[k] is not None]
        if f["extraction_type"] == "explicit" and not all(_printed(n, f["source_text"]) for n in shown):
            out.append((field, i, "number not in its quote"))
        if f["low"] is not None and f["high"] is not None and f["low"] > f["high"]:
            out.append((field, i, "low is above high"))
        if f["unit"] == "percent" and field.endswith("margin_actual") and abs(f["value"]) > 100:
            out.append((field, i, "margin outside -100% to 100%"))
        if field == "eps_actual" and abs(f["value"]) > 200:
            out.append((field, i, "EPS too large, check the unit"))
    for i, c in enumerate(record["guidance_magnitude"] or []):
        if not quoted(c["source_text"], body):
            out.append(("guidance_magnitude", i, "quote not found in filing"))
    for name in ("event_category", "guidance_direction", "novelty", "reporting_period"):
        source = record[name].get("source_text")
        if source and not quoted(source, body):
            out.append((name, 0, "quote not found in filing"))
    if record["guidance_direction"]["value"] not in ("not_disclosed", "unclear") and not record["guidance_direction"]["source_text"]:
        out.append(("guidance_direction", 0, "direction given without a quote"))
    return out
