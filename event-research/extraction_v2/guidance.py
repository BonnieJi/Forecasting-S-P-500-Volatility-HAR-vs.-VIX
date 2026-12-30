"""Derive guidance directions from quoted current and previous guidance."""
import copy
import math

from extraction_v2.schema import SCALE, check_guidance


def midpoint(side):
    if side["status"] == "available" and side["form"] == "range":
        return {"value": (side["low"] + side["high"]) / 2, "unit": side["unit"],
                "extraction_type": "calculated"}
    return {"value": None, "unit": side["unit"], "extraction_type": "unavailable"}


def unavailable_midpoint(unit=None):
    return {"value": None, "unit": unit, "extraction_type": "unavailable"}


def eq(a, b):
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def convert(side, unit, currency):
    if side["currency"] != currency:
        return None
    if side["unit"] == unit:
        factor = 1
    elif side["unit"] in SCALE and unit in SCALE:
        factor = SCALE[side["unit"]] / SCALE[unit]
    else:
        return None
    out = dict(side)
    for k in ("low", "high", "value"):
        if out[k] is not None:
            out[k] = out[k] * factor
    out["unit"] = unit
    return out


def bounds(side):
    if side["form"] == "range":
        return side["low"], side["high"]
    if side["form"] == "point":
        return side["value"], side["value"]
    return None


def numerical(cur, prev):
    """Return calculated direction and range change."""
    a, b = bounds(cur), bounds(prev)
    if a is not None and b is not None:
        width_a, width_b = a[1] - a[0], b[1] - b[0]
        if cur["form"] == "range" and prev["form"] == "range":
            width = "unchanged" if eq(width_a, width_b) else "narrowed" if width_a < width_b else "widened"
        else:
            width = "unavailable"
        if eq(a[0], b[0]) and eq(a[1], b[1]):
            return "same", width
        up0, up1 = a[0] > b[0] and not eq(a[0], b[0]), a[1] > b[1] and not eq(a[1], b[1])
        dn0, dn1 = a[0] < b[0] and not eq(a[0], b[0]), a[1] < b[1] and not eq(a[1], b[1])
        if (up0 or up1) and not (dn0 or dn1):
            return "raised", width
        if (dn0 or dn1) and not (up0 or up1):
            return "lowered", width
        return "unclear", width

    # One-sided guidance: compare only like bounds, or disjoint intervals.
    if cur["form"] == prev["form"] == "lower_bound":
        x, y = cur["low"], prev["low"]
    elif cur["form"] == prev["form"] == "upper_bound":
        x, y = cur["high"], prev["high"]
    else:
        x = y = None
    if x is not None:
        return ("same" if eq(x, y) else "raised" if x > y else "lowered"), "unavailable"
    if prev["form"] == "lower_bound" and a is not None:
        if a[0] > prev["low"]:
            return "raised", "unavailable"
        if a[1] < prev["low"]:
            return "lowered", "unavailable"
    if prev["form"] == "upper_bound" and a is not None:
        if a[1] < prev["high"]:
            return "lowered", "unavailable"
        if a[0] > prev["high"]:
            return "raised", "unavailable"
    return "unclear", "unavailable"


def finalize_item(item):
    g = copy.deepcopy(item)
    cur, prev = g["current"], g["previous"]
    stated = g["stated_change"]
    said = stated["direction"] if stated else None
    direction, kind, width = "unknown", "unavailable", "unavailable"
    change = unavailable_midpoint(cur["unit"])
    conflicts = []

    if prev["status"] == "unavailable":
        # An explicit initiation is the only case in which absence of previous
        # guidance establishes that the guidance is new.
        if said == "newly_issued":
            direction, kind = "newly_issued", "explicit"
    elif g["comparability"] == "not_comparable":
        direction = "unclear"
    elif cur["form"] == "withdrawn" or said == "withdrawn":
        if said == "withdrawn" and cur["form"] == "withdrawn":
            direction, kind = "withdrawn", "explicit"
        else:
            direction = "unclear"
            conflicts.append("Withdrawal is not consistently recorded in current guidance and stated change.")
    else:
        p = convert(prev, cur["unit"], cur["currency"]) if cur["unit"] is not None else None
        calc = "unclear"
        if p is not None:
            calc, width = numerical(cur, p)
            cm, pm = midpoint(cur), midpoint(p)
            if cm["value"] is not None and pm["value"] is not None:
                change = {"value": cm["value"] - pm["value"], "unit": cur["unit"],
                          "extraction_type": "calculated"}
        if said == "newly_issued":
            direction = "unclear"
            conflicts.append("Current filing describes guidance as newly issued, but previous comparable guidance exists.")
        elif said in ("raised", "lowered"):
            if calc in ("raised", "lowered") and calc != said:
                direction = "unclear"
                conflicts.append(f"Filing states {said}; numerical comparison gives {calc}.")
            else:
                direction, kind = said, "explicit"
        elif said == "reaffirmed":
            if calc in ("raised", "lowered"):
                direction = "unclear"
                conflicts.append(f"Filing states reaffirmed; numerical comparison gives {calc}.")
            else:
                direction, kind = "reaffirmed", "explicit"
        elif calc in ("raised", "lowered"):
            direction, kind = calc, "calculated"
        else:
            # Identical or similar values alone do not establish reaffirmation.
            direction = "unclear"
            if calc == "same":
                kind = "calculated"

    cur["midpoint"] = midpoint(cur)
    prev["midpoint"] = midpoint(prev)
    g.update({
        "direction": direction, "comparison_type": kind, "midpoint_change": change,
        "range_change": width, "conflicts": conflicts,
    })
    return g


def summarize(items):
    if not items:
        return "not_disclosed"
    ds = {g["direction"] for g in items}
    if "raised" in ds and "lowered" in ds:
        return "mixed"
    if len(ds) == 1:
        return next(iter(ds))
    known = ds - {"unknown"}
    if len(known) == 1:
        return next(iter(known))
    if not known:
        return "unknown"
    # A filing-level summary is only a convenience; retain every item.
    changes = known & {"raised", "lowered", "withdrawn"}
    if len(changes) == 1 and known <= changes | {"reaffirmed", "unclear", "newly_issued"}:
        return next(iter(changes))
    if "reaffirmed" in known and known <= {"reaffirmed", "unclear", "newly_issued"}:
        return "reaffirmed"
    return "unclear"


def finalize(rec, docs):
    errors = check_guidance(rec, docs)
    if errors:
        raise ValueError("\n".join(errors))
    items = [finalize_item(g) for g in rec["guidance"]]
    return {"accession": rec["accession"], "guidance": items, "summary": summarize(items)}
