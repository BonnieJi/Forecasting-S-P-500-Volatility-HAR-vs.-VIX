"""Revised extraction schema, version 2.0.

The model supplies evidence. Deterministic code calculates midpoints and directions.
"""
import re

VERSION = "2.0"
DIRECTIONS = ["raised", "lowered", "reaffirmed", "withdrawn", "newly_issued", "unclear", "unknown"]
FORMS = ["range", "point", "lower_bound", "upper_bound", "qualitative", "withdrawn"]
UNITS = ["one", "thousand", "million", "billion", "per_share", "percent", "percentage_points",
         "basis_points", "ratio", "count", None]
PERIOD_TYPES = ["quarterly", "annual", "half_year", "year_to_date", "long_term", "unspecified"]
SCALE = {"one": 1, "thousand": 1e3, "million": 1e6, "billion": 1e9}
QUAL_CATEGORIES = [
    "demand_acceleration_or_deterioration",
    "customer_orders_and_cancellations",
    "backlog_changes",
    "pricing_and_competitive_pressure",
    "operational_constraints",
    "supply_chain_developments",
    "capacity_and_utilization",
    "management_outlook",
    "material_risks",
    "changes_in_business_conditions",
]

GUIDANCE_SIDE = [
    "status", "form", "low", "high", "value", "unit", "currency", "qualifier",
    "statement", "extraction_type", "source_accession", "source_text",
]
GUIDANCE_ITEM = [
    "metric", "scope", "basis", "fiscal_period", "period_type", "current", "previous",
    "comparability", "stated_change", "notes",
]
STATED = ["direction", "source_text"]
QUAL_ITEM = [
    "category", "statement", "source_text", "extraction_type", "period", "direction",
    "novelty", "confidence",
]
NOVELTY = ["status", "previous_accession", "previous_source_text", "explanation"]
CONFIDENCE = ["level", "reason"]


def normalize(text):
    text = (text or "").translate(str.maketrans({
        "’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-", "−": "-", "|": " ",
        "\u00a0": " ", "\u2009": " ", "\u202f": " ",
    }))
    return re.sub(r"\s+", "", text).lower()


def quote_found(quote, text):
    if not isinstance(quote, str) or not quote.strip():
        return False
    body = normalize(text)
    pieces = [normalize(p) for p in re.split(r"\s*(?:\.\.\.|…)\s*", quote) if normalize(p)]
    pos = 0
    for p in pieces:
        found = body.find(p, pos)
        if found < 0:
            return False
        pos = found + len(p)
    return bool(pieces)


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def keys(obj, expected, where, errors):
    if not isinstance(obj, dict):
        errors.append(f"{where}: expected an object")
        return False
    missing = set(expected) - set(obj)
    extra = set(obj) - set(expected)
    if missing or extra:
        errors.append(f"{where}: missing {sorted(missing)}, unexpected {sorted(extra)}")
    return not missing


def check_side(side, name, accession, docs, where, errors):
    if not keys(side, GUIDANCE_SIDE, where, errors):
        return
    if side["status"] == "unavailable":
        for k in GUIDANCE_SIDE:
            if k != "status" and side[k] is not None:
                errors.append(f"{where}: unavailable guidance must have null {k}")
        return
    if side["status"] != "available":
        errors.append(f"{where}: invalid status {side['status']}")
    if side["form"] not in FORMS:
        errors.append(f"{where}: invalid form {side['form']}")
    if side["unit"] not in UNITS:
        errors.append(f"{where}: invalid unit {side['unit']}")
    if side["qualifier"] not in ["exact", "approximate", "strict_inequality", "inclusive_bound", None]:
        errors.append(f"{where}: invalid qualifier {side['qualifier']}")
    if side["extraction_type"] not in ["explicit", "calculated", "inferred"]:
        errors.append(f"{where}: invalid extraction type")
    for k in ("low", "high", "value"):
        if side[k] is not None and not number(side[k]):
            errors.append(f"{where}: {k} must be numeric or null")
    lo, hi, v = side["low"], side["high"], side["value"]
    if number(lo) and number(hi) and lo > hi:
        errors.append(f"{where}: low exceeds high")
    form = side["form"]
    if form == "range" and not (number(lo) and number(hi)):
        errors.append(f"{where}: range needs low and high")
    if form == "point" and not number(v):
        errors.append(f"{where}: point needs value")
    if form == "lower_bound" and not (number(lo) and hi is None):
        errors.append(f"{where}: lower bound needs only low")
    if form == "upper_bound" and not (number(hi) and lo is None):
        errors.append(f"{where}: upper bound needs only high")
    if form in ("range", "point", "lower_bound", "upper_bound") and side["unit"] is None:
        errors.append(f"{where}: numeric guidance needs a unit")
    if side["unit"] in list(SCALE) + ["per_share"] and not side["currency"]:
        errors.append(f"{where}: monetary guidance needs currency")
    src = side["source_accession"]
    if src not in docs:
        errors.append(f"{where}: source {src} is not the current filing or an eligible earlier filing")
    elif not quote_found(side["source_text"], docs[src]):
        errors.append(f"{where}: quotation not found in {src}")
    if name == "current" and src != accession:
        errors.append(f"{where}: current guidance must come from the current filing")


def check_guidance(rec, docs):
    errors = []
    if not keys(rec, ["accession", "guidance"], "guidance record", errors):
        return errors
    acc = rec["accession"]
    if not isinstance(rec["guidance"], list):
        return ["guidance must be a list"]
    seen = set()
    for i, g in enumerate(rec["guidance"]):
        w = f"guidance[{i}]"
        if not keys(g, GUIDANCE_ITEM, w, errors):
            continue
        if not g["metric"] or not g["fiscal_period"]:
            errors.append(f"{w}: metric and fiscal period are required")
        if g["period_type"] not in PERIOD_TYPES:
            errors.append(f"{w}: invalid period type")
        if g["comparability"] not in ["comparable", "not_comparable", "unavailable"]:
            errors.append(f"{w}: invalid comparability")
        check_side(g["current"], "current", acc, docs, w + ".current", errors)
        check_side(g["previous"], "previous", acc, docs, w + ".previous", errors)
        prev = g["previous"]
        if isinstance(prev, dict):
            if (prev.get("status") == "unavailable") != (g["comparability"] == "unavailable"):
                errors.append(f"{w}: comparability conflicts with previous guidance availability")
        st = g["stated_change"]
        if st is not None and keys(st, STATED, w + ".stated_change", errors):
            if st["direction"] not in ["raised", "lowered", "reaffirmed", "withdrawn", "newly_issued"]:
                errors.append(f"{w}: invalid stated change")
            if not quote_found(st["source_text"], docs.get(acc, "")):
                errors.append(f"{w}: stated-change quotation not found in current filing")
        key = tuple(normalize(str(g[k])) for k in ("metric", "scope", "basis", "fiscal_period"))
        if key in seen:
            errors.append(f"{w}: duplicate metric, scope, basis and period")
        seen.add(key)
    return errors


def check_qualitative(rec, docs):
    errors = []
    if not keys(rec, ["accession", "qualitative"], "qualitative record", errors):
        return errors
    acc = rec["accession"]
    if not isinstance(rec["qualitative"], list):
        return ["qualitative must be a list"]
    for i, q in enumerate(rec["qualitative"]):
        w = f"qualitative[{i}]"
        if not keys(q, QUAL_ITEM, w, errors):
            continue
        if q["category"] not in QUAL_CATEGORIES:
            errors.append(f"{w}: invalid category")
        if not isinstance(q["statement"], str) or not q["statement"].strip():
            errors.append(f"{w}: statement required")
        if not quote_found(q["source_text"], docs.get(acc, "")):
            errors.append(f"{w}: quotation not found in current filing")
        if q["extraction_type"] not in ["explicit", "inferred"]:
            errors.append(f"{w}: invalid extraction type")
        if not q["period"]:
            errors.append(f"{w}: period required; use 'unspecified' if unknown")
        if q["direction"] not in ["positive", "negative", "mixed", "unclear"]:
            errors.append(f"{w}: invalid direction")
        n = q["novelty"]
        if keys(n, NOVELTY, w + ".novelty", errors):
            if n["status"] not in ["new", "repeated", "updated", "unknown"]:
                errors.append(f"{w}: invalid novelty")
            if not n["explanation"]:
                errors.append(f"{w}: novelty explanation required")
            pa = n["previous_accession"]
            if n["status"] in ("repeated", "updated") and not pa:
                errors.append(f"{w}: repeated or updated fact needs previous evidence")
            if pa is not None:
                if pa == acc or pa not in docs:
                    errors.append(f"{w}: novelty source is not an eligible earlier filing")
                elif not quote_found(n["previous_source_text"], docs[pa]):
                    errors.append(f"{w}: previous novelty quotation not found")
            elif n["previous_source_text"] is not None:
                errors.append(f"{w}: previous quotation without previous accession")
        c = q["confidence"]
        if keys(c, CONFIDENCE, w + ".confidence", errors):
            if c["level"] not in ["high", "medium", "low"]:
                errors.append(f"{w}: invalid confidence")
            if not c["reason"]:
                errors.append(f"{w}: confidence reason required")
            if c["level"] == "high" and q["extraction_type"] == "inferred":
                errors.append(f"{w}: inferred facts cannot have high confidence")
    return errors


def _enum(values, nullable=False):
    return {"enum": list(values) + ([None] if nullable and None not in values else [])}


def _obj(props):
    return {"type": "object", "properties": props, "required": list(props), "additionalProperties": False}


def json_schema():
    """Machine-readable description of finalized records."""
    s = {"type": "string"}
    ns = {"type": ["string", "null"]}
    nn = {"type": ["number", "null"]}
    midpoint = _obj({
        "value": nn, "unit": _enum(UNITS), "extraction_type": _enum(["calculated", "unavailable"]),
    })
    side = _obj({
        "status": _enum(["available", "unavailable"]),
        "form": _enum(FORMS, True), "low": nn, "high": nn, "value": nn,
        "unit": _enum(UNITS), "currency": ns,
        "qualifier": _enum(["exact", "approximate", "strict_inequality", "inclusive_bound", None]),
        "statement": ns, "extraction_type": _enum(["explicit", "calculated", "inferred", None]),
        "source_accession": ns, "source_text": ns,
    })
    final_side = _obj({**side["properties"], "midpoint": midpoint})
    guidance = _obj({
        "metric": s, "scope": s, "basis": ns, "fiscal_period": s,
        "period_type": _enum(PERIOD_TYPES), "current": final_side, "previous": final_side,
        "comparability": _enum(["comparable", "not_comparable", "unavailable"]),
        "stated_change": {"anyOf": [_obj({
            "direction": _enum(["raised", "lowered", "reaffirmed", "withdrawn", "newly_issued"]),
            "source_text": s}), {"type": "null"}]},
        "direction": _enum(DIRECTIONS),
        "comparison_type": _enum(["explicit", "calculated", "unavailable"]),
        "midpoint_change": midpoint,
        "range_change": _enum(["narrowed", "widened", "unchanged", "unavailable"]),
        "conflicts": {"type": "array", "items": s},
        "notes": ns,
    })
    qualitative = _obj({
        "category": _enum(QUAL_CATEGORIES), "statement": s, "source_text": s,
        "extraction_type": _enum(["explicit", "inferred"]), "period": s,
        "direction": _enum(["positive", "negative", "mixed", "unclear"]),
        "novelty": _obj({
            "status": _enum(["new", "repeated", "updated", "unknown"]),
            "previous_accession": ns, "previous_source_text": ns, "explanation": s,
        }),
        "confidence": _obj({"level": _enum(["high", "medium", "low"]), "reason": s}),
    })
    numeric = _obj({
        "value": nn, "low": nn, "high": nn, "unit": s, "currency": ns, "period": s,
        "basis": _enum(["GAAP", "non-GAAP", None]),
        "comparison": _enum(["yoy", "qoq", None]), "description": ns, "source_text": s,
        "extraction_type": _enum(["explicit", "calculated", "inferred"]),
    })
    timestamp = _obj({
        "accession": s,
        "sec_filing_date": ns,
        "sec_acceptance_utc": ns,
        "verified_public_availability_utc": ns,
        "verified_public_availability_source": ns,
        "public_availability_status": _enum(["verified", "unknown"]),
        "pipeline_first_seen_utc": ns,
    })
    out = _obj({
        "schema_version": {"const": VERSION},
        "accession": s,
        "numeric_facts": {"type": "object", "additionalProperties": {
            "anyOf": [{"type": "null"}, {"type": "array", "items": numeric}]}},
        "guidance": {"type": "array", "items": guidance},
        "qualitative": {"type": ["array", "null"], "items": qualitative},
        "timestamps": timestamp,
        "human_validation": {"const": "pending"},
    })
    out["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    out["title"] = "Revised filing extraction"
    return out
