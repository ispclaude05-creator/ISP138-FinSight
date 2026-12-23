"""Vercel Python function: POST /api/ask. Scenario agent for the maths; its answers are written by the
Explainer agent and approved by the Compliance Guard before they are shown."""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

AGENTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("01 Intake Agent", "02 Scenario Agent", "03 Explainer Agent", "04 Compliance Guard"):
    sys.path.insert(0, os.path.join(AGENTS, d))
from explainer.pipeline import explain_checked  # noqa: E402
from scenario.web import MAX_BODY, handle  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        status, out = handle(self.rfile.read(min(n, MAX_BODY + 1)), explain=explain_checked)
        data = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
