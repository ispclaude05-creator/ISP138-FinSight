"""python -m intake statement.pdf [--password X] [--no-claude]  ->  draft snapshot JSON on stdout."""
import argparse
import json
import sys
from pathlib import Path

from .pipeline import Unreadable, draft
from .reader_text import PasswordRequired, WrongPassword

p = argparse.ArgumentParser(prog="python -m intake")
p.add_argument("pdf", type=Path)
p.add_argument("--password")
p.add_argument("--no-claude", action="store_true", help="read the PDF's own text only")
a = p.parse_args()
try:
    out = draft(a.pdf.read_bytes(), password=a.password, use_claude=not a.no_claude)
except PasswordRequired:
    sys.exit("This PDF is password-protected: pass --password")
except WrongPassword:
    sys.exit("Wrong password")
except Unreadable:
    sys.exit("Scanned PDF: only Claude can read it (set ANTHROPIC_API_KEY)")
json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
print()
