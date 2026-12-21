"""python -m intake statement.pdf [--password X]  ->  draft snapshot JSON on stdout."""
import argparse
import json
import sys
from pathlib import Path

from .pipeline import Unreadable, draft
from .reader_text import PasswordRequired, WrongPassword

p = argparse.ArgumentParser(prog="python -m intake")
p.add_argument("pdf", type=Path)
p.add_argument("--password")
a = p.parse_args()
try:
    out = draft(a.pdf.read_bytes(), password=a.password)
except PasswordRequired:
    sys.exit("This PDF is password-protected: pass --password")
except WrongPassword:
    sys.exit("Wrong password")
except Unreadable:
    sys.exit("Claude couldn't read it: check ANTHROPIC_API_KEY and try again")
json.dump(out, sys.stdout, indent=2, ensure_ascii=False)
print()
