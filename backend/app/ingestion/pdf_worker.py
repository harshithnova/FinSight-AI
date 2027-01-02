"""Isolated PyMuPDF worker. No database connection, agent or network client."""
import json
import sys
from pathlib import Path

import pymupdf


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
        headers = []
        total = 0
        has_content = False
        for page in pdf:
            has_content = has_content or bool(page.get_contents())
            tp = page.get_textpage()
            text = tp.extractText()
            headers.append("".join(b[4] for b in sorted(tp.extractBLOCKS(), key=lambda b:b[1]) if b[6]==0)[:420])
            total += len(text)
            if len(text) > 150000 or total > 12000000:
                return dict(count=count, issue="parser_limit", pages=[])
            pages.append(text)
        if not has_content or pdf.is_repaired:
            raise ValueError
        return dict(count=count, issue=None, pages=pages, headers=headers)


if __name__ == "__main__":
    try:
        payload = extract(sys.argv[1], int(sys.argv[2]))
        Path(sys.argv[3]).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf8")
    except Exception:
        sys.exit(2)
