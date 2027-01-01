import re


def chunks(text, size=1200, overlap=150):
    """Split one page, preferring paragraphs, then line and word boundaries."""
    if not 0 <= overlap < size:
        raise ValueError("invalid overlap")
    text = re.sub(r"[ \t]+", " ", text.replace("\r\n", "\n")).strip()
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            for separator in ("\n\n", "\n", " "):
                cut = text.rfind(separator, start + max(1, size // 2), end + 1)
                if cut > start:
                    end = cut
                    break
        piece = text[start:end].strip()
        if piece:
            yield piece
        if end == len(text):
            break
        start = end - min(overlap, (end - start) // 3)
        if start < end and not text[start - 1].isspace():
            space = text.find(" ", start, end)
            if space >= 0:
                start = space + 1
