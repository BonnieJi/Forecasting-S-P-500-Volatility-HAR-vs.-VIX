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


def label(event_type):
    return TAXONOMY.get(event_type, "other")
