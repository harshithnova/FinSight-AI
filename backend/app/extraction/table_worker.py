"""Run only inside the bounded extraction subprocess."""
import json
from pathlib import Path
import sys

import pymupdf


def main(folder):
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from backend.app.extraction.layout import read_rows
    from backend.app.extraction.tables import cells, columns

    args = json.loads((folder/"request.json").read_text("utf8"))
    found = []
    issues = []
    with pymupdf.open(folder/"report.pdf") as pdf:
        for statement in args["statements"]:
            n = statement["pdf_page"]
            if not 1<=n<=len(pdf):
                raise ValueError
            page = pdf[n-1]
            side = statement["region"]
            rows = [[c for c in row if side=="full" or (c.x<page.mediabox.width/2)==(side=="left")]
                    for row in read_rows(page)]
            rows = [line for line in rows if line]
            if not columns(rows,args["year"]):
                issues.append(f"unmapped_columns:{n}:{side}")
            found.extend(cells(rows,statement,args["year"],args["currency"],args["unit"]))
            if len(found)>500:
                raise ValueError
    (folder/"result.json").write_text(json.dumps([found,issues]),"utf8")


if __name__=="__main__":
    main(Path(sys.argv[1]))
