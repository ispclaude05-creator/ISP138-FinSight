"""Vercel Python function: serves every page from its own agent's folder, so no file is copied.
vercel.json rewrites each route (/, /scenario, /login, ...) to ?name=<key of PAGES>."""
import os
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

AGENTS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # the folder holding the agents
PAGES = {  # fixed table: the query string can only pick one of these, never a path
    "intake": ("01 Intake Agent/public/index.html", "text/html; charset=utf-8"),
    "scenario": ("02 Scenario Agent/public/index.html", "text/html; charset=utf-8"),
    "profiles": ("02 Scenario Agent/public/profiles.json", "application/json; charset=utf-8"),
    "analysis": ("03 Explainer Agent/public/index.html", "text/html; charset=utf-8"),
    "safety": ("04 Compliance Guard/public/index.html", "text/html; charset=utf-8"),
    "login": ("00 Account/public/login.html", "text/html; charset=utf-8"),
    "setup": ("00 Account/public/setup.html", "text/html; charset=utf-8"),
    "profile": ("00 Account/public/profile.html", "text/html; charset=utf-8"),
    "account.js": ("00 Account/public/account.js", "text/javascript; charset=utf-8"),
    "shell.css": ("00 Account/public/shell.css", "text/css; charset=utf-8"),
    "app": ("05 Dashboard/public/index.html", "text/html; charset=utf-8"),  # /dashboard, /transactions, /analytics, ...
    "ui.js": ("05 Dashboard/public/ui.js", "text/javascript; charset=utf-8"),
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
