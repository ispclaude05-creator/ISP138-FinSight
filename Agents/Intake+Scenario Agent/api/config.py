"""Vercel Python function: GET /api/config. Public Supabase settings for sign-in, and whether AI explanations are on.
The anon key is meant for browsers (Row Level Security protects the data). Never put the service_role key here."""
import json
import os
from http.server import BaseHTTPRequestHandler


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        data = json.dumps({"supabase_url": os.environ.get("SUPABASE_URL") or None,
                           "supabase_anon_key": os.environ.get("SUPABASE_ANON_KEY") or None,
                           # whether AI explanations can run: the same keys scenario/agent.py reads. Never the key itself.
                           "ai": bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"))}).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.send_header("cache-control", "no-store")
        self.end_headers()
        self.wfile.write(data)
