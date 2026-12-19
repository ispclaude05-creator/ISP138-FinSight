"""Vercel Python function: serves the two agents' pages from their own folders, so no file is copied.
vercel.json rewrites / -> ?name=intake, /scenario -> ?name=scenario, /profiles.json -> ?name=profiles."""
import os
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

AGENTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the folder holding both agents
PAGES = {  # fixed table: the query string can only pick one of these, never a path
    "intake": ("01 Intake Agent/public/index.html", "text/html; charset=utf-8"),
    "scenario": ("02 Scenario Agent/public/index.html", "text/html; charset=utf-8"),
    "profiles": ("02 Scenario Agent/public/profiles.json", "application/json; charset=utf-8"),
}


def page(name):
    path, ctype = PAGES.get(name, PAGES["intake"])
    with open(os.path.join(AGENTS, path), "rb") as f:
        return f.read(), ctype


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data, ctype = page((parse_qs(urlparse(self.path).query).get("name") or ["intake"])[0])
        self.send_response(200)
        self.send_header("content-type", ctype)
        self.send_header("content-length", str(len(data)))
        self.send_header("cache-control", "public, max-age=0, must-revalidate")
        self.end_headers()
        self.wfile.write(data)
