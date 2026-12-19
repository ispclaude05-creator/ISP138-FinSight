"""Local preview: python serve.py  ->  http://localhost:8000  (same API code as on Vercel)."""
import importlib.util
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("ask", ROOT / "api" / "ask.py")
ask = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ask)


class Local(SimpleHTTPRequestHandler):
    def do_POST(self):
        if self.path != "/api/ask":
            return self.send_error(404)
        ask.handler.do_POST(self)


if __name__ == "__main__":
    print("FinSight Scenario agent on http://localhost:8000")
    ThreadingHTTPServer(("", 8000), partial(Local, directory=str(ROOT / "public"))).serve_forever()
