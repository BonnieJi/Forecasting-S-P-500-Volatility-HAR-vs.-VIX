"""Point-in-time supplier and competitor map."""
import pandas as pd

# How a positive demand or outlook event travels. Negative events flip the sign
# for the exposed company and its suppliers. Competitors stay unranked.
TRANSMITS = {
    "guidance": True,
    "earnings": True,
    "capex": True,
    "contract": True,
    "export_control": True,
    "disruption": True,
}


def load(path):
    edges = pd.read_csv(path)
    edges["valid_from"] = pd.to_datetime(edges["valid_from"])
    edges["valid_to"] = pd.to_datetime(edges["valid_to"])
    return edges


def active(edges, asof):
    day = pd.Timestamp(asof)
    ok = edges["valid_from"] <= day
    ok &= edges["valid_to"].isna() | (edges["valid_to"] >= day)
    return edges[ok]


def suppliers(edges, customer):
    hit = edges[(edges.customer == customer) & (edges.relation != "competes_with")]
    return list(hit.itertuples(index=False))


def competitors(edges, ticker):
    hit = edges[(edges.relation == "competes_with") & ((edges.supplier == ticker) | (edges.customer == ticker))]
    names = set(hit.supplier) | set(hit.customer)
    names.discard(ticker)
    return sorted(names)


def direction(event_type, tone):
    if event_type in ("export_control", "disruption"):
        return -1
    if tone == "negative":
        return -1
    if tone == "positive":
        return 1
    return 0


def propagate(event, edges, asof):
    """Direct company, then suppliers one and two hops away."""
    live = active(edges, asof)
    sign = direction(event["event_type"], event["tone"])
    hops = []
    hops.append({
        "ticker": event["ticker"],
        "hop": 0,
        "via": event["ticker"],
        "relation": "direct",
        "direction": sign,
        "why": f"{event['ticker']} filed a {event['event_type']} event",
    })
    if not TRANSMITS.get(event["event_type"]):
        return hops, competitors(live, event["ticker"])
    frontier = [(event["ticker"], 0)]
    seen = {event["ticker"]}
    while frontier:
        customer, hop = frontier.pop(0)
        if hop >= 2:
            continue
        for edge in suppliers(live, customer):
            if edge.supplier in seen:
                continue
            seen.add(edge.supplier)
            hops.append({
                "ticker": edge.supplier,
                "hop": hop + 1,
                "via": customer,
                "relation": edge.relation,
                "direction": sign,
                "why": f"{edge.supplier} {edge.relation.replace('_', ' ')} {customer}",
            })
            frontier.append((edge.supplier, hop + 1))
    return hops, competitors(live, event["ticker"])
