"""Vercel Python function: POST /api/intake  {action: "read" | "snapshot", ...}  (Intake agent)"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Agents", "01 Intake Agent"))
from intake.web import MAX_BODY, handle  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        status, out = handle(self.rfile.read(min(n, MAX_BODY + 1)))
        data = json.dumps(out, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)
