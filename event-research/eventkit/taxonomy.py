"""Explicit event taxonomy. Extraction fills these labels and never a trade side."""

TAXONOMY = {
    "earnings": "earnings_release",
    "guidance": "guidance_update",
    "contract": "order_or_contract",
    "capex": "capex_change",
    "export_control": "export_control",
    "disruption": "supply_disruption",
}

ALLOWED = set(TAXONOMY.values()) | {"other"}

# Changes smaller than these are treated as flat.
FLAT_GROWTH = 0.01
FLAT_SURPRISE = 0.005
FLAT_MARGIN_BPS = 50
GUIDANCE_SIGN = {"raised": 1, "reaffirmed": 0, "lowered": -1, "withdrawn": -1}


def label(event_type):
    return TAXONOMY.get(event_type, "other")


def _sign(value, flat):
    if value is None or value != value:
        return None
    return 1 if value > flat else -1 if value < -flat else 0


def components(event):
    """Sign of each economic part of an earnings event. None means not disclosed.

    The top line uses the best benchmark available, in this order: analyst consensus,
    the company's own earlier guidance, then growth on the year. The basis is recorded
    because beating consensus and growing on the year are different claims.
    """
    for basis, field, flat in (
        ("consensus", "revenue_surprise_pct", FLAT_SURPRISE),
        ("own guidance", "revenue_vs_own_guidance_pct", FLAT_SURPRISE),
        ("year on year", "revenue_yoy_pct", FLAT_GROWTH),
    ):
        top = _sign(event.get(field), flat)
        if top is not None:
            break
    else:
        basis = None
    return {
        "top_line_sign": top,
        "top_line_basis": basis,
        "guidance_sign": GUIDANCE_SIGN.get(event.get("guidance_direction")),
        "margin_sign": _sign(event.get("operating_margin_change_bps"), FLAT_MARGIN_BPS),
    }


def economic_label(parts):
    """favorable, unfavorable, mixed, neutral, or unknown.

    Describes the announcement, not the expected return. A good quarter can be priced in.
    """
    signs = [parts[k] for k in ("top_line_sign", "guidance_sign", "margin_sign") if parts[k] is not None]
    if len(signs) < 2:
        return "unknown"
    if any(s > 0 for s in signs) and any(s < 0 for s in signs):
        return "mixed"
    if any(s > 0 for s in signs):
        return "favorable"
    if any(s < 0 for s in signs):
        return "unfavorable"
    return "neutral"
