"""Publication-only presentation. Never repair or rewrite archived excerpts."""
import re
from decimal import Decimal, localcontext

from .financial_calculations import display

LABELS = {
    "revenue": "Revenue from operations", "profit": "Group profit",
    "revenue_change": "Revenue change", "profit_change": "Group profit change",
    "revenue_growth": "Revenue growth", "profit_growth": "Group profit growth",
    "net_margin": "Net profit margin", "margin_change": "Net margin change",
}
from .comparison import EXTRA
LABELS.update({name:name.replace("_"," ").capitalize() for name in EXTRA})
for key in ("revenue", "profit", "net_margin"):
    LABELS["previous_" + key] = LABELS[key] + " (prior year)"


def disclosure(text):
    """Select only intact sentences with an explicit subject and exposure."""
    candidates = []
    for block in re.split(r"\n\s*\n", text):
        line = " ".join(block.split())
        for sentence in re.split(r"(?<=[.!?])\s+", line):
            subject = re.match(r"^(?:The )?(Group|Company|We)\b", sentence)
            if not subject or not sentence.endswith(".") or len(sentence) > 390:
                continue
            if not re.search(r"\b(is exposed to|faces|may suffer|could adversely affect|is subject to)\b",
                             sentence, re.I):
                continue
            if (not re.search(r"\b(risks?|losses?|exposure|volatility|uncertainty)\b", sentence, re.I)
                    or re.search(r"opportunit|mitigat|[\u0300-\u036f]|[<>|�]|\d\s+\d|\s[.,]|\b(?!a\b|I\b)\w\b", sentence, re.I)
                    or re.search(r"\b(?:rev enue|grow th|tech nology|req uire|ab ility)\b", sentence, re.I)):
                continue
            candidates.append((subject[1] != "Group", sentence))
    if candidates:
        other, sentence = min(candidates, key=lambda item: item[0])
        return ("Company commentary" if other else "Group disclosure"), sentence
    if re.search(r"opportunit|will strengthen|demand drivers", text, re.I):
        return "Outlook or opportunity", None
    if re.search(r"[\u0300-\u036f�]|\s[.,]|\brev enue\b", text):
        return "Uncertain word spacing or characters", None
    return "No complete risk statement with clear scope", None


def risks(excerpts):
    by_company = {}
    for e in excerpts:
        scope, quote = disclosure(e["text"])
        e.update(scope=scope, quote=quote)
        by_company.setdefault(e["company"], []).append(e)
    result = []
    for company, group in by_company.items():
        best = min(group, key=lambda e: (not e["quote"], e["scope"] != "Group disclosure"))
        if best["quote"]:
            result.append(dict(company=company, scope=best["scope"], quote=best["quote"], links=[best["n"]]))
        else:
            explanations = {
                "Outlook or opportunity": "Outlook commentary does not establish a risk.",
                "Uncertain word spacing or characters": "Damaged text prevents a reliable quotation.",
                "No complete risk statement with clear scope": "The passage lacks a complete risk statement with clear scope.",
            }
            reasons = list(dict.fromkeys(explanations[e["scope"]] for e in group))
            result.append(dict(company=company, scope="Evidence gap", quote=None,
                               reason=" ".join(reasons), links=[e["n"] for e in group]))
    return result


def comparisons(visible):
    groups = {}
    for row in visible:
        groups.setdefault(row["label"], {})[row["company"]] = row
    for label, cells in groups.items():
        leaders = [r for r in cells.values() if r["lead"]]
        leader = "Tie" if len(leaders) > 1 else leaders[0]["company"] if leaders else "—"
        refs = list(dict.fromkeys(i for r in cells.values() for i in r["links"]))
        sentence = ""
        if len(cells) == 2 and len(leaders) == 1:
            high = leaders[0]
            low = next(r for r in cells.values() if r is not high)
            with localcontext() as ctx:
                ctx.prec = max(100, len(high["exact"]), len(low["exact"]))
                gap = display(Decimal(high["exact"]) - Decimal(low["exact"]))
            if high["unit"] == "crore":
                delta = "₹" + gap + " crore"
            else:
                delta = gap + " percentage points"
            if gap == "0.00":
                delta = "less than 0.01 " + ("crore" if high["unit"] == "crore" else "percentage points")
            sentence = f"{high['company']}’s {label.lower()} exceeded {low['company']}’s by {delta}."
        elif len(cells)>2 and len(leaders)==1:
            sentence=f"{leaders[0]['company']} led on {label.lower()} among {len(cells)} available values."
        elif len(leaders) > 1:
            sentence = f"{' and '.join(r['company'] for r in leaders)} tied on {label.lower()}."
        elif len(cells) == 1:
            r = next(iter(cells.values()))
            sentence = f"{r['company']} reported {label.lower()} of {r['shown']}."
        yield dict(label=label, cells=cells, leader=leader, sentence=sentence, refs=refs)
