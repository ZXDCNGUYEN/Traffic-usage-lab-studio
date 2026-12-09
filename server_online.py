"""Additive HTTPS deployment adapter; local server.py is unchanged."""
import os
import re
from pathlib import Path
from web_capacity import BoundedHTTPServer, AUTH_SLOTS
from urllib.parse import urlsplit
import server as app
from accounts import Accounts, AccountError
from owner_admin import provision_owner
from lab_data import LabData

class OnlineHandler(app.Handler):
    def valid_host(self):
        return self.headers.get('Host', '').lower() == self.server.public_host

    def send_header(self, keyword, value):
        if keyword.lower() == 'set-cookie':
            value += '; Secure'
        super().send_header(keyword, value)

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        self.send_header('Strict-Transport-Security', 'max-age=86400')
        super().end_headers()

    def list_directory(self, path):
        self.send_error(403)
        return None

    def do_GET(self):
        if self.path == '/healthz':
            self.respond(200, {'ok': True})
            return
        super().do_GET()

    def do_POST(self):
        if not self.valid_host():
            self.respond(403, {'error': 'Invalid host'})
            return
        if urlsplit(self.path).path != '/api/iot':
            if self.headers.get('Origin') != 'https://' + self.server.public_host:
                self.respond(403, {'error': 'Invalid origin'})
                return
            # The original handler expects HTTP because it was designed for localhost.
            # Adapt only after checking the actual public HTTPS origin.
            self.headers.replace_header('Origin', 'http://' + self.headers['Host'])
        if urlsplit(self.path).path in {'/api/account/login', '/api/account/register'}:
            if not AUTH_SLOTS.acquire(blocking=False):
                self.respond(503, {'error': 'Máy chủ đang xử lý đăng nhập khác. Thử lại sau.'}, {'Retry-After': '3'})
                return
            try:
                super().do_POST()
            finally:
                AUTH_SLOTS.release()
        else:
            super().do_POST()


def main():
    host = (os.environ.get('TRAFFIC_PUBLIC_HOST') or os.environ.get('RENDER_EXTERNAL_HOSTNAME', '')).strip().lower()
    if not re.fullmatch(r'[a-z0-9]+(?:[a-z0-9.-]*[a-z0-9])?', host) or '.' not in host:
        raise SystemExit('Set RENDER_EXTERNAL_HOSTNAME or TRAFFIC_PUBLIC_HOST to the public hostname only.')
    if app.TURNSTILE.local_test or app.TURNSTILE.site_key.startswith('1x000000') or app.TURNSTILE.secret_key.startswith('1x000000'):
        raise SystemExit('Turnstile test keys are not allowed online.')
    data_dir = Path(os.environ.get('TRAFFIC_DATA_DIR', str(app.ROOT / 'data'))).resolve()
    if data_dir == app.WEB or app.WEB in data_dir.parents:
        raise SystemExit('Database must be outside web directory.')
    data_dir.mkdir(parents=True, exist_ok=True)
    app.ACCOUNTS = Accounts(data_dir / 'accounts.sqlite3')
    app.LAB = LabData(app.ACCOUNTS)
    app.ACCOUNTS.initialize()
    app.LAB.initialize()
    app.v3.initialize(app.ACCOUNTS)
    app.community.initialize(app.ACCOUNTS)
    app.plus.initialize(app.ACCOUNTS)
    try:
        if provision_owner(app.ACCOUNTS):
            print("Owner administrator ready.", flush=True)
    except AccountError as error:
        raise SystemExit(str(error)) from None
    with BoundedHTTPServer(('0.0.0.0', int(os.environ.get('PORT', '10000'))), OnlineHandler) as httpd:
        httpd.public_host = host
        print(f'Traffic Usage Lab online: https://{host}', flush=True)
        httpd.serve_forever()

if __name__ == '__main__':
    main()
