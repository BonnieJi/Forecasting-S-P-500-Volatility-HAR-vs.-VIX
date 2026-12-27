"""What the announcement said, in numbers. Read only from the filing itself.

Every value comes from the press release that defines the event, so it was public
at the event's own timestamp. A value that cannot be read is None, never a guess.

Analyst surprise needs a consensus estimate, and an SEC filing does not contain one.
Those fields stay None unless data/consensus.csv supplies an estimate dated before
the announcement. Company-guidance comparisons are separate fields with their own names.
"""
import re
from pathlib import Path

import pandas as pd
from bs4 import BeautifulSoup

from eventkit import timing
from eventkit.extract import plain
from eventkit.identity import MONTHS, QUARTERS, QWORD

CONSENSUS = Path(__file__).resolve().parents[1] / "data" / "consensus.csv"
SHORT = "Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec"
CORE = ["revenue", "eps_diluted", "gross_margin", "operating_margin"]

ROWS = {
    "revenue": [
        r"^total (?:net )?(?:revenues?|sales)(?: and other)?(?:,? net)?$",
        r"^(?:net )?(?:revenues?|sales)(?:,? net)?$",
        r"^consolidated (?:net )?(?:revenues?|sales)$",
        r"^(?:total )?sales and service revenues$",
    ],
    "gross_profit": [r"^(?:total )?gross (?:profit|margin)$"],
    "cost_of_revenue": [
        r"^total costs? of (?:net )?(?:revenues?|sales|goods sold|products sold)",
        r"^costs? of (?:net )?(?:revenues?|sales|goods sold|products sold)",
    ],
    "operating_income": [
        r"^(?:total |consolidated )?operating (?:income|profit|earnings|\(?loss\)?)(?: ?[/(]? ?\(?(?:loss|income)\)?)?$",
        r"^(?:income|profit|earnings|\(?loss\)?)(?: ?[/(]? ?\(?(?:loss|income)\)?)? from operations$",
    ],
    "eps_diluted": [
        r"^(?:-|–|—)?\s*diluted\b(?!.*(?:shares|weighted))",
        r"diluted .{0,40}per .{0,20}share",
        r"per .{0,20}share.{0,60}diluted",
        r"per .{0,20}share.{0,20}assuming dilution",
    ],
}


# ---------- tables ----------

def _grid(table):
    """Rows of (start, end, text), with colspans expanded so headers line up."""
    rows = []
    for tr in table.find_all("tr"):
        cells, col = [], 0
        for td in tr.find_all(["td", "th"]):
            # Some filing software leaves hidden columns in the source. They shift the headers.
            if "display:none" in (td.get("style") or "").replace(" ", "").lower():
                continue
            try:
                span = max(1, int(td.get("colspan", 1)))
            except ValueError:
                span = 1
            text = re.sub(r"\s+", " ", td.get_text(" ", strip=True).replace("\xa0", " ")).strip()
            if text:
                cells.append((col, col + span, text))
            col += span
        if cells:
            rows.append(cells)
    return rows


def _number(text):
    raw = text.replace("$", "").replace(" ", "")
    if not re.fullmatch(r"[(\-–—]?[(]?\d[\d,]*(?:\.\d+)?\)?|[(\-–—]?\.\d+\)?", raw):
        return None
    value = float(re.sub(r"[^\d.]", "", raw))
    return -value if raw[0] in "(-–—" else value


def _split_row(cells):
    """Label and numeric cells. Percent columns are changes, not amounts."""
    label, values = "", []
    for i, (start, end, text) in enumerate(cells):
        value = _number(text)
        after = cells[i + 1][2] if i + 1 < len(cells) else ""
        if value is not None and label:
            if not (after.startswith("%") or after.startswith(")%")):
                values.append((start, end, value))
        elif not label and re.search(r"[A-Za-z]", text):
            label = text
    clean = re.sub(r"\s*(?:\(\d+\)|\([a-z]\)|\*+|:)\s*$", "", label).strip().lower()
    return re.sub(r"\s+", " ", clean), values


def _is_header(cells):
    """No amounts: only words, dates and years."""
    for _, _, text in cells:
        value = _number(text)
        if value is not None and not (2000 <= value <= 2100 and "." not in text and "," not in text):
            return False
    return True


def _period(text):
    """(length, end date, year) from one column's stacked header text."""
    low = text.lower()
    length = None
    if re.search(r"three[\s-]months?|\bquarters?\b|13[\s-]weeks|thirteen|14[\s-]weeks|\bq[1-4]\b|\b[1-4]q", low):
        length = "quarter"
    if re.search(r"(?:six|nine|twelve)[\s-]months|(?:26|39|40|52|53)[\s-]weeks|twenty|thirty-nine|fifty", low):
        length = "longer"
    elif length is None and re.search(r"\byears?\b|\bfull[\s-]year\b|\bfy\b", low):
        length = "longer"
    date = re.search(rf"(?i)\b({MONTHS}|{SHORT})\.?\s+(\d{{1,2}})\b", text)
    year = re.search(r"\b(20\d{2})\b", text)
    short = re.search(r"(?i)\bq[1-4]\s*(?:fy)?\s*['’]?(\d{2})\b|\b[1-4]q\s*['’]?(\d{2})\b", text)
    y = int(year.group(1)) if year else None
    if y is None and short:
        y = 2000 + int(short.group(1) or short.group(2))
    end = None
    if date and y:
        try:
            end = pd.Timestamp(f"{date.group(1)[:3]} {date.group(2)} {y}")
        except ValueError:
            end = None
    quarter = re.search(r"(?i)\bq([1-4])\b|\bq([1-4])['’]|\b([1-4])q", text)
    word = re.search(rf"(?i)\b({QWORD})[\s-]+quarter", text)
    q = int(next(g for g in quarter.groups() if g)) if quarter else QUARTERS[word.group(1).lower()] if word else None
    return length, end, y, q


def _columns(header_rows, values):
    out = []
    for start, end, value in values:
        parts = [t for row in header_rows for (a, b, t) in row if a < end and start < b]
        out.append((_period(" ".join(parts)), value))
    return out


def _pick(columns, filed):
    """Current quarter and the same quarter a year earlier."""
    quarters = [(p, v) for p, v in columns if p[0] != "longer"]
    dated = [(p, v) for p, v in quarters if p[1] is not None and pd.Timedelta(0) < filed - p[1]]
    if dated:
        latest = max(p[1] for p, _ in dated)
        if filed - latest > pd.Timedelta(days=80):
            return None, None
        now = next(v for p, v in dated if p[1] == latest)
        old = next((v for p, v in dated if 350 <= (latest - p[1]).days <= 380), None)
        return now, old
    named = [(p, v) for p, v in quarters if p[2] is not None]
    if not named:
        return None, None
    top = max((p[2], p[3] or 0) for p, _ in named)
    if top[0] < filed.year - 1:
        return None, None
    now = next(v for p, v in named if (p[2], p[3] or 0) == top)
    old = next((v for p, v in named if (p[2], p[3] or 0) == (top[0] - 1, top[1])), None)
    return now, old


def _unit(table):
    """Dollar scale printed on the statement, or in the caption just above it."""
    def scale(text):
        hit = re.search(r"(?:\bin|\$|\(|dollars?)\s*(?:U\.?S\.?\s+)?(?:dollars?\s+)?(thousands|millions|billions)\b", text, re.I)
        return {"thousands": 1e3, "millions": 1e6, "billions": 1e9}[hit.group(1).lower()] if hit else None

    inside = scale(table.get_text(" ", strip=True)[:3000])
    if inside:
        return inside
    above, size = [], 0
    for node in table.find_all_previous(string=True):
        above.append(str(node))
        size += len(node)
        if size > 1200:
            break
    # Nearest caption wins, so read backwards one piece at a time.
    for piece in above:
        if scale(piece):
            return scale(piece)
    return scale(" ".join(reversed(above)))


def income_statement(html, filed):
    """(amounts, dollar scale) from the table that has revenue, profit and per-share rows."""
    soup = BeautifulSoup(html, "html.parser")
    best, best_score = {}, 0
    for table in soup.find_all("table"):
        if table.find("table"):
            continue
        rows = _grid(table)
        headers, found, started, section, has_income = [], {}, False, "", False
        for cells in rows:
            if _is_header(cells):
                # New dates partway down start a new block, such as the year-to-date half.
                if re.search(r"\b20\d{2}\b|(?i:months ended|quarter)", " ".join(c[2] for c in cells)):
                    if started:
                        headers, started = [], False
                    headers.append(cells)
                elif len(cells) == 1:
                    section = cells[0][2].lower()
                continue
            started = True
            label, values = _split_row(cells)
            if not label or not values:
                continue
            has_income = has_income or label in ("net income", "net earnings", "net income (loss)")
            # "Diluted earnings per share:" on its own line, with the amounts underneath.
            if "per share" in label and "diluted" in section and "diluted" not in label:
                label = "diluted " + label if label.startswith("net ") else label
            for field, patterns in ROWS.items():
                for order, pattern in enumerate(patterns):
                    if not re.search(pattern, label):
                        continue
                    now, old = _pick(_columns(headers, values), filed)
                    if now is None or (field == "eps_diluted" and abs(now) >= 200):
                        continue
                    if field not in found or order < found[field][0]:
                        found[field] = (order, now, old)
                    break
        # Segment tables also have revenue and profit. Only the real statement has per-share rows.
        score = len(found) + (3 if "eps_diluted" in found else 0)
        if "revenue" in found and (len(found) >= 2 or has_income) and score > best_score:
            best, best_score = {**found, "unit": _unit(table)}, score
    unit = best.pop("unit", None)
    return {k: (v[1], v[2]) for k, v in best.items()}, unit


# ---------- guidance ----------

NOUN = r"(?:guidance|outlook|forecast|(?:full[- ]year|fiscal|annual) .{0,30}(?:expectations?|targets?))"
MOVES = {
    "raised": rf"\b(?:rais(?:es|ed|ing)|increas(?:es|ed|ing)|lift(?:s|ed|ing)|boost(?:s|ed|ing))\b[^.;•]{{0,90}}{NOUN}|{NOUN}[^.;•]{{0,40}}\b(?:raised|increased)\b",
    "lowered": rf"\b(?:lower(?:s|ed|ing)|cut(?:s|ting)?|reduc(?:es|ed|ing)|decreas(?:es|ed|ing))\b[^.;•]{{0,60}}{NOUN}|{NOUN}[^.;•]{{0,40}}\b(?:lowered|reduced|cut)\b",
    "reaffirmed": rf"\b(?:reaffirm\w*|reiterat\w*|maintain(?:s|ed|ing)|confirm(?:s|ed|ing))\b[^.;•]{{0,90}}{NOUN}",
    "withdrawn": rf"\b(?:withdr[ae]w\w*|suspend(?:s|ed|ing))\b(?!.{{0,20}}(?:\d-year|cash flow))[^.;•]{{0,60}}{NOUN}",
}
NOT_GUIDANCE = re.compile(
    r"forward-looking|undertake|obligation|risks? |uncertaint|could |may |might |no assurance|credit facility|dividend", re.I)


def _sentences(text):
    return re.split(r"(?<=[a-z\d)%][.!?])\s+(?=[A-Z“\"])|[•▪·●]", text)


def guidance_language(text):
    """Direction in the company's own words, with the sentence that says so."""
    hits = {}
    for sentence in _sentences(text):
        if NOT_GUIDANCE.search(sentence) or len(sentence) > 900:
            continue
        for move, pattern in MOVES.items():
            m = re.search(pattern, sentence, re.I)
            if m and move not in hits:
                start = max(0, m.start() - 60)
                hits[move] = sentence[start:m.end() + 120].strip()
    if "withdrawn" in hits:
        return "withdrawn", hits["withdrawn"]
    if "raised" in hits and "lowered" in hits:
        return "mixed", hits["raised"] + " | " + hits["lowered"]
    for move in ("raised", "lowered", "reaffirmed"):
        if move in hits:
            return move, hits[move]
    return None, None


SCALE = {"billion": 1e9, "bn": 1e9, "b": 1e9, "million": 1e6, "m": 1e6}
MONEY = r"\$\s?(\d[\d,]*(?:\.\d+)?)\s*(billion|million|bn|[BM]\b)?"


def _money(number, unit, fallback=None):
    unit = (unit or fallback or "").lower()
    if unit not in SCALE:
        return None
    return float(number.replace(",", "")) * SCALE[unit]


def _midpoint(passage):
    """(midpoint, explicit range?) for the first forward-looking amount in the passage."""
    m = re.search(rf"{MONEY}\s*(?:to|and|-|–|—)\s*{MONEY}", passage)
    if m:
        low, high = _money(m.group(1), m.group(2), m.group(4)), _money(m.group(3), m.group(4), m.group(2))
        if low and high and 0 < high - low <= 0.35 * high:
            return (low + high) / 2, True
    m = re.search(rf"{MONEY},?\s*(?:plus or minus|\+\s?/\s?[-–−]|±)", passage)
    if m:
        return _money(m.group(1), m.group(2)), True
    m = re.search(rf"(?i)(?:expect\w*|guidance|outlook|forecast\w*|anticipat\w*)[^.;•]{{0,60}}?(?:approximately|about|to be|of|at least|to)\s+{MONEY}", passage)
    return (_money(m.group(1), m.group(2)), False) if m else (None, False)


FORWARD = re.compile(r"(?i)outlook|guidance|expect|forecast|anticipat")
QUARTER_AHEAD = re.compile(
    rf"(?i)\b(?:{QWORD}|next|current|coming)[\s-]+(?:fiscal\s+)?quarter(?:\s+(?:of\s+)?(?:fiscal\s+)?(?:year\s+)?20\d{{2}})?"
    r"|\bF?Q[1-4]\b(?:\s+(?:fiscal\s+|FY\s*)?(?:year\s+)?20\d{2})?|\bquarter ending\b")
YEAR_AHEAD = re.compile(r"(?i)\b(?:full[\s-]year|fiscal year|fiscal|full fiscal year|for|FY)\s*(?:fiscal\s+)?(?:year\s+)?(20\d{2})\b(?!\s+(?:first|second|third|fourth))|\b(20\d{2})\s+(?:full[\s-]year\s+)?(?:guidance|outlook|revenue|sales|net sales)")


def revenue_guidance(text, revenue=None):
    """Next-quarter and full-year revenue midpoints, in dollars, where stated.

    A range or a plus-or-minus is how companies write guidance and never how they
    write results. A single number counts only straight after a word like "expects".
    """
    out = {"next_quarter": None, "full_year": None, "full_year_label": None}
    for m in re.finditer(r"(?i)\b(?:revenues?|net sales|sales)\b", text):
        before, passage = text[max(0, m.start() - 420):m.start()], text[m.start():m.start() + 170]
        # Stop at the next metric so a margin or cost range is not read as revenue.
        cut = re.search(r"(?i)\b(?:gross margin|operating (?:expenses?|income|margin)|EBITDA|earnings per|EPS|cash flow|capital expend|net income|expenses)\b", passage)
        if cut:
            passage = passage[:cut.start()]
        lead = text[max(0, m.start() - 60):m.start()]
        value, ranged = _midpoint(passage)
        if value is None:
            value, ranged = _midpoint(lead + passage)
            if ranged:
                value = None
        if value is None or value < 5e7 or not FORWARD.search(before + passage):
            continue
        spans = [x.span() for x in QUARTER_AHEAD.finditer(before + passage)]
        quarter = [end for _, end in spans]
        # "Second quarter of fiscal 2027" names a quarter, not the year.
        years = [y for y in YEAR_AHEAD.finditer(before + passage)
                 if not any(a <= y.start() < b for a, b in spans)]
        near = lambda spots: min((abs(x - len(before)) for x in spots), default=10_000)
        full = near([y.start() for y in years]) < near(quarter)
        if not full and not quarter:
            continue
        if revenue:
            size = value / revenue
            # Size settles it when a passage mentions both periods.
            if not (0.6 <= size <= 1.6 if not full else 2.0 <= size <= 8.0):
                continue
            if not ranged and abs(size - 1) < 0.002:
                continue
        key = "full_year" if full else "next_quarter"
        if out[key] is None:
            out[key] = value
            if full:
                pick = min(years, key=lambda y: abs(y.start() - len(before)))
                out["full_year_label"] = pick.group(1) or pick.group(2)
    return out


# ---------- orders ----------

AWARD = (
    r"(?:awarded|received|won|secured|signed|booked)\b[^.;•$]{0,120}(?:contracts?|orders?|awards?|agreements?|modification)[^.;•$]{0,60}"
    r"|(?:contracts?|orders?|awards?|agreements?)\b[^.;•$]{0,60}(?:valued at|worth|totaling|totalling|include|for|of)[^.;•$]{0,30}"
    r"|(?:awarded|received|won|secured|signed)\s+(?:an?\s+|over\s+|more than\s+|approximately\s+)*"
)


def order_value(text):
    """Largest stated contract or order amount, with its sentence.

    Backlog, order totals for the quarter, charges and financing are not new contracts.
    """
    best, quote = None, None
    for sentence in _sentences(text):
        if len(sentence) > 700 or re.search(
            r"(?i)backlog|book-to-bill|total (?:company )?orders|orders? (?:increased|grew|of)|new orders of|credit|notes|repurchase"
            r"|acqui|agreements? to sell|definitive agreement|loan|operating profit|contract mix|margins?\b|from the U\.S\. government|net awards|licen[sc]e"
            r"|charges?\b|terminat|settle|sales (?:in|for|increased|decreased)|forward-looking", sentence):
            continue
        for m in re.finditer(rf"(?i)(?:{AWARD}){MONEY}", sentence):
            value = _money(m.group(1), m.group(2))
            if value and (best is None or value > best):
                best, quote = value, sentence.strip()[:300]
    return best, quote


# ---------- consensus ----------

def load_consensus(path=CONSENSUS):
    """Optional file: ticker, period_end, metric, estimate, as_of, source.

    metric is revenue, eps or next_quarter_revenue. `as_of` is when the estimate was current.
    """
    if not Path(path).exists():
        return None
    frame = pd.read_csv(path)
    frame["period_end"] = pd.to_datetime(frame["period_end"])
    frame["as_of"] = pd.to_datetime(frame["as_of"], utc=True)
    return frame


def consensus_for(frame, event, metric):
    """Latest estimate dated strictly before the announcement. Later ones are look-ahead."""
    if frame is None or event.get("period_end") is None:
        return None
    limit = timing.to_utc(event["first_accepted_at"])
    announced = event.get("announced_on")
    if announced is not None and not pd.isna(announced):
        # Only the date is known, so the estimate must predate that whole day.
        limit = min(limit, pd.Timestamp(announced).tz_localize(timing.SOURCE_TZ).tz_convert("UTC"))
    hit = frame[
        (frame.ticker == event["ticker"]) & (frame.metric == metric)
        & ((frame.period_end - event["period_end"]).abs() <= pd.Timedelta(days=7))
        & (frame.as_of < limit)
    ]
    return None if hit.empty else hit.sort_values("as_of").iloc[-1]


# ---------- one event ----------

def _ratio(a, b):
    return None if a is None or b is None or b <= 0 else a / b


def _change(a, b):
    return None if a is None or b is None or b <= 0 else a / b - 1


def extract(event, documents, consensus=None):
    """Fundamental fields for one event, from its primary filing's exhibits."""
    filed = timing.to_utc(event["accepted_at"]).tz_localize(None)
    shown = [d for d in documents if d["type"].startswith("EX-99")] or documents[:1]
    statement, unit = {}, None
    for doc in shown:
        candidate, scale = income_statement(doc["html"], filed)
        if len(candidate) > len(statement):
            statement, unit = candidate, scale
    get = lambda k: statement.get(k, (None, None))
    (rev, rev0), (eps, eps0), (op, op0) = get("revenue"), get("eps_diluted"), get("operating_income")
    gp, gp0 = get("gross_profit")
    if gp is None:
        cost, cost0 = get("cost_of_revenue")
        gp = None if rev is None or cost is None else rev - abs(cost)
        gp0 = None if rev0 is None or cost0 is None else rev0 - abs(cost0)
    if rev is not None and rev <= 0:
        rev = rev0 = None
    gm, gm0, om, om0 = _ratio(gp, rev), _ratio(gp0, rev0), _ratio(op, rev), _ratio(op0, rev0)
    if gm is not None and not -1 <= gm <= 1:
        gm = gm0 = None
    if om is not None and not -5 <= om <= 1:
        om = om0 = None
    bps = lambda a, b: None if a is None or b is None else round((a - b) * 1e4, 1)

    text = " ".join(plain(d["html"]) for d in shown)
    direction, quote = guidance_language(text)
    order, order_quote = order_value(text)
    dollars = None if rev is None or unit is None else rev * unit
    ahead = revenue_guidance(text, dollars)

    rev_est = consensus_for(consensus, event, "revenue")
    eps_est = consensus_for(consensus, event, "eps")
    next_est = consensus_for(consensus, event, "next_quarter_revenue")
    found = sum(v is not None for v in (rev, eps, gm, om))
    return {
        "revenue_usd": dollars,
        "revenue_yoy_pct": _change(rev, rev0),
        "eps_diluted": eps,
        "eps_diluted_prior_year": eps0,
        "eps_change": None if eps is None or eps0 is None else round(eps - eps0, 4),
        "gross_margin": gm,
        "gross_margin_change_bps": bps(gm, gm0),
        "operating_margin": om,
        "operating_margin_change_bps": bps(om, om0),
        "guidance_direction": direction,
        "guidance_basis": "company wording" if direction else None,
        "guidance_evidence": quote,
        "guided_next_quarter_revenue_usd": ahead["next_quarter"],
        "guided_full_year_revenue_usd": ahead["full_year"],
        "guided_full_year_label": ahead["full_year_label"],
        "guided_next_quarter_growth_pct": _change(ahead["next_quarter"], dollars),
        "order_value_usd": order,
        "order_evidence": order_quote,
        "order_value_to_revenue": None if order is None or not dollars else order / (4 * dollars),
        "revenue_surprise_pct": None if rev_est is None else _change(dollars, float(rev_est.estimate)),
        "eps_surprise_pct": None if eps_est is None else _change(eps, float(eps_est.estimate)),
        "guidance_surprise_pct": None if next_est is None else _change(ahead["next_quarter"], float(next_est.estimate)),
        "consensus_source": None if rev_est is None else str(rev_est.source),
        "fields_found": found,
    }


def shingles(text, size=5):
    words = re.findall(r"[a-z]+|\d[\d,.]*", text.lower())
    return {" ".join(words[i:i + size]) for i in range(len(words) - size + 1)}


def novelty(current, earlier):
    """1 minus the largest share of this text already in one earlier release."""
    if not current:
        return None
    if not earlier:
        return None
    return round(1 - max(len(current & old) / len(current) for old in earlier), 3)


def add_history(rows):
    """Comparisons with the same issuer's earlier releases. Uses only the past.

    `rows` are event dicts holding fundamentals, in acceptance order. This finds
    guidance cuts that the release describes only as a new number.
    """
    last_results, last_year_guide = {}, {}
    for row in rows:
        row["revenue_vs_own_guidance_pct"] = None
        row["full_year_guidance_change_pct"] = None
        prior = last_results.get(row["cik"])
        gap = None
        if prior is not None and row["period_end"] is not None and prior["period_end"] is not None:
            gap = (row["period_end"] - prior["period_end"]).days
        if gap is not None and 80 <= gap <= 100 and prior["guided_next_quarter_revenue_usd"]:
            miss = _change(row["revenue_usd"], prior["guided_next_quarter_revenue_usd"])
            # A gap this large means the two numbers are not the same measure.
            row["revenue_vs_own_guidance_pct"] = miss if miss is not None and abs(miss) < 0.5 else None
        label = row["guided_full_year_label"]
        if label:
            key = (row["cik"], label)
            change = _change(row["guided_full_year_revenue_usd"], last_year_guide.get(key))
            if change is not None and abs(change) < 0.5:
                row["full_year_guidance_change_pct"] = change
                if row["guidance_direction"] is None:
                    row["guidance_direction"] = "raised" if change > 0.002 else "lowered" if change < -0.002 else "reaffirmed"
                    row["guidance_basis"] = "midpoint versus the previous release"
            last_year_guide[key] = row["guided_full_year_revenue_usd"]
        if row["stage"] == "results":
            last_results[row["cik"]] = row
    return rows
