"""Plain text of an archived source, for checking quotes. PDFs give one text per page; a web page gives one text
(pages = [text]). The archived files are never modified."""
import html
import re
import unicodedata
from pathlib import Path


def norm(s):
    """Text compared for quotes: Unicode-normalised, whitespace collapsed. Nothing else is changed."""
    s = unicodedata.normalize("NFKC", s).replace("\u00ad", "")
    return re.sub(r"\s+", " ", s).strip()


def html_text(raw):
    s = re.sub(r"<!--.*?-->|<script.*?</script>|<style.*?</style>|<noscript.*?</noscript>", " ", raw, flags=re.S | re.I)
    s = re.sub(r"<(br|p|div|li|tr|h[1-6])\b", r"\n<\1", s, flags=re.I)
    return norm(html.unescape(re.sub(r"<[^>]+>", " ", s)))


def pages(path):
    path = Path(path)
    if path.suffix == ".pdf":
        from pypdf import PdfReader
        return [norm(p.extract_text() or "") for p in PdfReader(path).pages]
    return [html_text(path.read_text(encoding="utf-8", errors="replace"))]
