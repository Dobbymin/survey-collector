"""Measure embedded public data with a fixed synthetic 20 ms server query."""
import json, subprocess, sys, time
from datetime import date,timedelta
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlparse
from spa_test_server import SPAHandler

dist=Path(sys.argv[1]).resolve();output=Path(sys.argv[2]).resolve()
fragment=Path(sys.argv[3]).read_text()
class EmbeddedHandler(SPAHandler):
 def do_GET(self):
  if urlparse(self.path).path=='/':
   time.sleep(.02)
   html=(dist/'index.html').read_text().replace('<!--# include virtual="/_survey_initial" stub="survey_initial_empty" -->',fragment)
   body=html.encode();self.send_response(200);self.send_header('Content-Type','text/html; charset=utf-8'); self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body);return
  return super().do_GET()
server=ThreadingHTTPServer(('127.0.0.1',0),partial(EmbeddedHandler,directory=dist))
Thread(target=server.serve_forever,daemon=True).start()
try:
 subprocess.run([sys.executable,str(Path(__file__).with_name('measure_live_initial.py')),f'http://127.0.0.1:{server.server_port}/','synthetic-embedded',str(output),'5'],check=True)
finally:server.shutdown()
