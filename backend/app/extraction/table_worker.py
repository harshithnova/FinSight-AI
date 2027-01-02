"""Run only inside the bounded extraction subprocess."""
import json
from pathlib import Path
import sys

import pymupdf


def main(folder):
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from backend.app.extraction.layout import read_rows,compact
    from backend.app.extraction.tables import cells, columns

    args = json.loads((folder/"request.json").read_text("utf8"))
    from backend.app.extraction.verification import support, supplemental, liabilities
    found = []
    issues = []
    with pymupdf.open(folder/"report.pdf") as pdf:
        for key,anchors in args.get("anchors",{}).items():
            if not anchors:
                issues.append("unverified_"+key)
                continue
            anchor=anchors[0]
            text=compact(pdf[anchor["pdf_page"]-1].get_text())
            if key=="period_end":
                supported=str(args["year"]) in text and ("march" in text or "3103" in text)
            else:
                supported=bool(anchor["text"].strip()) and compact(anchor["text"]) in text
            if not supported:
                issues.append("unverified_"+key)
        for statement in args["statements"]:
            n = statement["pdf_page"]
            if not 1<=n<=len(pdf):
                raise ValueError
            page = pdf[n-1]
            side = statement["region"]
            rows = [[c for c in row if side=="full" or (c.x<page.mediabox.width/2)==(side=="left")]
                    for row in read_rows(page)]
            rows = [line for line in rows if line]
            if statement.get("manual"):
                found.extend(supplemental(rows,statement,args))
                continue
            if not columns(rows,args["year"]):
                issues.append(f"unmapped_columns:{n}:{side}")
            found.extend(cells(rows,statement,args["year"],args["currency"],args["unit"]))
            if args.get("verify"):
                found.extend(support(rows,statement,args))
            if len(found)>500:
                raise ValueError
    found.extend(list(liabilities(found,args)))
    (folder/"result.json").write_text(json.dumps([found,issues]),"utf8")


if __name__=="__main__":
    main(Path(sys.argv[1]))
