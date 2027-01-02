import hashlib
import logging
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin

import httpx2 as http
import pymupdf

YEAR = 2025
SOURCES = {
    "INFY": ("Infosys Limited",
             "https://www.infosys.com/investors/reports-filings/annual-report/annual/documents/infosys-ar-25.pdf"),
    "TCS": ("Tata Consultancy Services Limited",
            "https://www.tcs.com/content/dam/tcs/investor-relations/financial-statements/2024-25/ar/annual-report-2024-2025.pdf"),
}


def copy_envelope(blocks, target: Path, limit: int):
    digest = hashlib.sha256()
    with target.open("wb") as out:
        for block in blocks:
            if out.tell() + len(block) > limit:
                raise ValueError("oversize")
            digest.update(block)
            out.write(block)
    with target.open("rb") as f:
        if f.read(5) != b"%PDF-":
            raise ValueError("signature")
        f.seek(max(0, target.stat().st_size - 2048))
        if b"%%EOF" not in f.read():
            raise ValueError("incomplete")
    return digest.hexdigest()


def copy_pdf(blocks, target: Path, limit: int):
    digest = copy_envelope(blocks, target, limit)
    with pymupdf.open(stream=target.read_bytes(), filetype="pdf") as pdf:
        if not pdf.is_pdf or pdf.needs_pass or not len(pdf):
            raise ValueError("unreadable")
    return digest


def delay(header, attempt):
    if not header:
        return 2 ** attempt
    if header.isdecimal():
        return int(header)
    return max(0, (parsedate_to_datetime(header) - datetime.now(timezone.utc)).total_seconds())


def acquire(code, target, limit, local=None):
    url = SOURCES[code][1]
    if local:
        with Path(local).open("rb") as src:
            return copy_pdf(iter(lambda: src.read(65536), b""), target, limit)
    with http.Client(timeout=http.Timeout(45, connect=10), follow_redirects=False) as client:
        for attempt in range(3):
            wait = 2 ** attempt
            try:
                with client.stream("GET", url) as response:
                    if response.status_code == 200:
                        return copy_pdf(response.iter_bytes(65536), target, limit)
                    if response.is_redirect:
                        if urljoin(url, response.headers.get("location", "")) != url:
                            raise ValueError("unapproved redirect")
                        raise ValueError("redirect loop")
                    if response.status_code not in (408, 429, 500, 502, 503, 504):
                        raise ValueError(f"HTTP {response.status_code}")
                    wait = delay(response.headers.get("retry-after"), attempt)
            except http.TransportError:
                if attempt == 2:
                    raise
            if wait > 60 or attempt == 2:
                break
            logging.warning("%s transient failure, retry in %.1fs", code, wait)
            time.sleep(wait)
    raise ValueError("retry later")
