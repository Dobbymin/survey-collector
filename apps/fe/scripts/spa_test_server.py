"""Static file server with the application's explicit SPA route fallback."""
from http.server import SimpleHTTPRequestHandler
from urllib.parse import urlparse
import re


class SPAHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        path = urlparse(self.path).path
        if path.rstrip("/") in ("/surveys", "/history", "/admin", "/dashboard") or re.fullmatch(r"/surveys/[^/]+/?", path):
            self.path = "/index.html"
        return super().do_GET()
