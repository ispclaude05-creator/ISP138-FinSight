"""Local preview of the combined site (all four agents + account pages):  python serve.py  ->  http://localhost:8000
Same routes and API code as on Vercel."""
import importlib.util
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "api" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.handler


API = {"/api/intake": load("intake"), "/api/ask": load("ask"), "/api/guard": load("guard")}
CONFIG = load("config")
PAGE = load("page")
ROUTES = {r["source"]: r["destination"].split("=")[1] for r in json.load(open(ROOT / "vercel.json"))["rewrites"]}


class Local(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path not in API:
            return self.send_error(404)
        API[self.path].do_POST(self)

    def do_GET(self):
        if self.path == "/api/config":
            return CONFIG.do_GET(self)
        name = ROUTES.get(self.path.split("?")[0])
        if not name:
            return self.send_error(404)
        self.path = f"/api/page?name={name}"
        PAGE.do_GET(self)


if __name__ == "__main__":
    print("FinSight on http://localhost:8000")
    ThreadingHTTPServer(("", 8000), Local).serve_forever()
