"""Read financial statement geometry without relying on page or column order."""
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal
import re

import pymupdf

METRICS = {"revenue_from_operations": "revenuefromoperations",
           "profit_for_year": "profitfortheyear"}
TITLE = "consolidatedstatementofprofitandloss"


def compact(text):
    return re.sub(r"[\W_]+", "", text.casefold().replace("&", "and"))


def amount(raw):
    text = raw.strip().replace("−", "-")
    if text in ("", "-", "–", "—"):
        return None
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1].strip()
    text = re.sub(r"^(?:₹|INR)\s*", "", text, flags=re.I)
    if text.startswith("-") and not negative:
        negative = True
        text = re.sub(r"^-\s*(?:₹|INR)?\s*", "", text)
    text = re.sub(r"\s*,\s*", ",", text)
    text = re.sub(r"[\u00a0\u202f ]+", ",", text)
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]+)?", text):
        raise ValueError("invalid_number")
    return Decimal(("-" if negative else "") + text.replace(",", ""))


@dataclass(frozen=True)
class Cell:
    raw: str
    box: tuple
    decoded: str = ""

    @property
    def x(self):
        return (self.box[0] + self.box[2]) / 2


def read_rows(page):
    # Some subset fonts omit ToUnicode entries. PyMuPDF substitutes the
    # glyph ID. Require a missing mapping in the trace and a unique digit
    # from another embedded subset of the same typeface.
    digits = defaultdict(set)
    missing = set()
    for span in page.get_texttrace():
        for char, gid, _, _ in span["chars"]:
            if char == 0xfffd:
                missing.add((span["font"], gid))
    if missing:
        for xref, _, _, name, *_ in page.get_fonts():
            family = name.split("+")[-1]
            if not any(font == family for font, _ in missing):
                continue
            data = page.parent.extract_font(xref)[3]
            if data:
                font = pymupdf.Font(fontbuffer=data)
                for digit in "0123456789":
                    gid = font.has_glyph(ord(digit))
                    if gid and (family, gid) in missing:
                        digits[family, gid].add(digit)
    cells = []
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_DICT & ~pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]:
        for line in block.get("lines", []):
            raw = decoded = ""
            for span in line["spans"]:
                raw += span["text"]
                for ch in span["text"]:
                    options = digits.get((span["font"], ord(ch)), ())
                    if ch == chr(96) and span["font"].lower() == "rupee":
                        decoded += "₹"
                    else:
                        decoded += next(iter(options)) if len(options) == 1 else ch
            if raw.strip():
                cells.append(Cell(raw, line["bbox"], decoded))
    rows = []
    for cell in sorted(cells, key=lambda c: c.box[1]):
        if not rows or cell.box[1] - rows[-1][0].box[1] > 3:
            rows.append([])
        rows[-1].append(cell)
    return [sorted(row, key=lambda c: c.x) for row in rows]


def identify(rows, year):
    """Validate title, unit, date band and table context before reading amounts."""
    lines = [" ".join(c.decoded or c.raw for c in row) for row in rows]
    keys = list(map(compact, lines))
    title = next((i for i in range(min(8, len(rows)))
                  if any("".join(keys[i:i+k]) == TITLE or
                         "".join(keys[i:i+k]).startswith(TITLE + "fortheyearended")
                         for k in (1, 2, 3))), None)
    if title is None or any(k.startswith(("standalone", "tableofcontents", "annualhighlights",
                                          "managementcommentary", "notesformingpart"))
                            for k in keys[:8]):
        return None, "invalid_heading"
    band = rows[title+1:title+10]
    dates = [(i, c) for i, row in enumerate(band, title+1) for c in row
             if re.search(r"\b20\d\d\s*$", c.raw)]
    if len(dates) != 2 or len({i for i, _ in dates}) != 1:
        return None, "missing_or_ambiguous_headers"
    end = dates[0][0]
    header = " ".join(lines[title+1:end+1])
    if not re.search(r"(₹|\bINR)\s*crores?\b", header, re.I) or re.search(
            r"\b(USD|EUR|million|billion|lakh)\b|[$€]", header, re.I):
        return None, "incompatible_unit"
    columns = {}
    for _, cell in dates:
        y = int(cell.raw.strip()[-4:])
        if y not in (year, year-1) or y in columns:
            return None, "wrong_period"
        # Shared year-ended line or a separate date under each heading.
        prefix = compact(cell.raw[:-4])
        if prefix and prefix not in ("march31", "31march", "yearendedmarch31", "yearended31march"):
            return None, "wrong_period"
        if not prefix and not re.search(r"yearended(march31|31march)$", compact(lines[end-1])):
            return None, "wrong_period"
        if prefix and "yearended" not in compact(lines[end-1] + cell.raw):
            return None, "wrong_period"
        columns[y] = (cell, lines[end-1] + "\n" + cell.raw)
    body = "".join(keys[end+1:])
    if "tax" not in body or not any(v in body for v in METRICS.values()):
        return None, "insufficient_structure"
    return (end, columns, header), "statement"


def extract(rows, year):
    layout, reason = identify(rows, year)
    if not layout:
        return [], reason
    end, columns, header = layout
    left, right = sorted(c.x for c, _ in columns.values())
    gap = right - left
    if gap < 20:
        return [], "ambiguous_columns"
    output = []
    tax = False
    note_positions = [cell.x for row in rows[:end+1] for cell in row
                      if compact(cell.raw) in ("note", "notes")]
    for i in range(end+1, len(rows)):
        row = rows[i]
        label = row[0].raw
        if compact(label).startswith(("othercomprehensiveincome", "profitfortheyearattributable",
                                     "totalcomprehensiveincome", "attributableto")):
            break
        if compact(label) in ("taxexpense", "totaltaxexpense", "currenttax", "deferredtax"):
            tax = True
        for metric, target in METRICS.items():
            for length in range(1, min(3, i-end)+1):
                group = rows[i-length+1:i+1]
                raw_label = "\n".join(r[0].raw for r in group)
                if compact(raw_label) != target:
                    continue
                if metric == "profit_for_year" and not tax:
                    continue
                for y, (anchor, heading) in columns.items():
                    hits = [c for r in group for c in r[1:] if abs(c.x-anchor.x) < gap*.43
                            and all(abs(c.x-anchor.x) < abs(c.x-note) for note in note_positions)]
                    for hit in hits:
                        value = hit.decoded or hit.raw
                        warning = "glyph_recovered" if value != hit.raw else "ok"
                        try:
                            parsed = amount(value)
                        except ValueError:
                            parsed, warning = None, "invalid_number"
                        if parsed is None and warning == "ok":
                            warning = "missing_value"
                        output.append(dict(metric=metric, period_end=f"{y}-03-31", raw_label=raw_label,
                                           raw_value=hit.raw, year_header=heading, bbox=hit.box,
                                           header_bbox=anchor.box, unit_header=header,
                                           parsed_value=str(parsed) if parsed is not None else None,
                                           validation_reason=warning))
    return output, reason
