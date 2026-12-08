"""Minimal Render test service: checks whether Render's egress IP can call
the 115 web API and whether the saved 115 session is still valid.

Endpoints:
  GET /        -> "ok"
  GET /ip      -> {"egress_ip": ...}  (Render's outbound IP via ipinfo.io)
  GET /test115 -> {"login_status": bool, "root_items": int, "first": str,
                   "egress_ip": ...} (calls 115 webapi with cookies from env)

Env vars (set in Render dashboard, never committed):
  COOKIE_115   full cookie header, e.g. "CID=...; KID=...; SEID=...; UID=..."
"""
import json
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

UA = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')


def fetch(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode('utf-8', 'replace')


def egress_ip():
    try:
        return fetch('https://ipinfo.io/ip', {'User-Agent': UA}).strip()
    except Exception as e:
        return f'error: {e}'


def test115():
    cookie = os.environ.get('COOKIE_115', '')
    if not cookie:
        return {'error': 'COOKIE_115 env var not set'}
    headers = {'User-Agent': UA, 'Cookie': cookie}
    try:
        status = json.loads(fetch(
            'https://my.115.com/?ct=guide&ac=status', headers))
        login = bool(status.get('state'))
    except Exception as e:
        return {'login_status': False, 'error': f'status call failed: {e}'}
    if not login:
        return {'login_status': False, 'egress_ip': egress_ip()}
    try:
        root = json.loads(fetch(
            'https://webapi.115.com/files?aid=1&cid=0&limit=5&offset=0&show_dir=1',
            headers))
        data = root.get('data')
        items = data if isinstance(data, list) else (
            data.get('list') if isinstance(data, dict) else [])
        first = items[0].get('n') if items else None
        return {'login_status': True, 'root_items': len(items),
                'first': first, 'egress_ip': egress_ip()}
    except Exception as e:
        return {'login_status': True, 'error': f'list call failed: {e}',
                'egress_ip': egress_ip()}


class Handler(BaseHTTPRequestHandler):
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/':
            self._json({'ok': True})
        elif self.path == '/ip':
            self._json({'egress_ip': egress_ip()})
        elif self.path == '/test115':
            self._json(test115())
        else:
            self._json({'error': 'not found'}, 404)

    def log_message(self, *args):
        pass


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '10000'))
    ThreadingHTTPServer(('0.0.0.0', port), Handler).serve_forever()
