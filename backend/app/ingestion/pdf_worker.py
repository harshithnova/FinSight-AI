"""Isolated PyMuPDF worker. No database connection, agent or network client."""
import json
import sys
from pathlib import Path

import pymupdf


def regions(tp, width, height):
    """Split only with corroborating consecutive margin numbers, never by aspect alone."""
    lines = []
    labels = [set(), set()]
    for block in tp.extractDICT()["blocks"]:
        for line in block.get("lines", []):
            x, y, right, bottom = line["bbox"]
            value = "".join(s["text"] for s in line["spans"]).strip()
            if not value:
                continue
            cx, cy = (x+right)/2/width, (y+bottom)/2/height
            if (cy < .085 or cy > .915) and (cx < .16 or .41 < cx < .5 or cx > .84):
                if value.isdecimal() and 1 <= len(value) <= 4:
                    labels[int(cx>.5)].add(int(value))
            lines.append((cx, cy, value, line["bbox"], max(s["size"] for s in line["spans"]),
                          abs(line["dir"][1]) > .8))
    pairs = [(v,v+1) for v in labels[0] if v+1 in labels[1]]
    split = width > height and len(pairs) == 1
    result = []
    for index, side in enumerate(("left","right") if split else ("full",)):
        selected = [r for r in lines if not split or int(r[0]>.5)==index]
        header = sorted((r for r in selected if r[1]<.24 or (r[5] and r[4]>=10)), key=lambda r:(r[1],r[0]))
        single = labels[0] | labels[1]
        label = str(pairs[0][index]) if split else str(next(iter(single))) if len(single)==1 else None
        result.append(dict(region=side, printed_page=label,
                           fonts={v:round(size,1) for _,_,v,_,size,_ in header[:80]},
                           rotated=any(r[5] for r in selected),
                           header=[(v[:180],box) for _,_,v,box,_,_ in header[:80]],
                           body="\n".join(r[2] for r in selected)[:24000] if split else None))
    return result


def extract(file, limit):
    with pymupdf.open(file) as pdf:
        if not pdf.is_pdf or pdf.is_repaired or not pdf.page_count:
            raise ValueError
        count = pdf.page_count
        if pdf.needs_pass or pdf.metadata.get("encryption"):
            return dict(count=count, issue="encrypted", pages=[])
        if count > limit or pdf.xref_length() > 500000:
            return dict(count=count, issue="parser_limit", pages=[])
        pages = []
        layouts = []
        total = 0
        has_content = False
        for page in pdf:
            has_content = has_content or bool(page.get_contents())
            tp = page.get_textpage()
            text = tp.extractText()
            layouts.append(regions(tp, page.mediabox.width, page.mediabox.height))
            total += len(text)
            if len(text) > 150000 or total > 12000000:
                return dict(count=count, issue="parser_limit", pages=[])
            pages.append(text)
        if not has_content or pdf.is_repaired:
            raise ValueError
        return dict(count=count, issue=None, pages=pages, layouts=layouts)


if __name__ == "__main__":
    try:
        if sys.argv[2] == "preview":
            with pymupdf.open(sys.argv[1]) as pdf:
                page = pdf[int(sys.argv[4])-1]
                scale = min(1, 960/max(page.rect.width,page.rect.height))
                page.get_pixmap(matrix=pymupdf.Matrix(scale,scale)).save(sys.argv[3],jpg_quality=65)
            sys.exit(0)
        payload = extract(sys.argv[1], int(sys.argv[2]))
        Path(sys.argv[3]).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf8")
    except Exception:
        sys.exit(2)
