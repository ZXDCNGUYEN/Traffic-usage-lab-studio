"""Limit online request threads and expensive password operations on small instances."""
from http.server import ThreadingHTTPServer
from threading import BoundedSemaphore
from ai_runtime import setting

AUTH_SLOTS = BoundedSemaphore(setting('TRAFFIC_AUTH_CONCURRENT', 1, 1, 2))
BUSY_BODY = b'{"error":"Server busy"}'
BUSY_RESPONSE = (
    b'HTTP/1.1 503 Service Unavailable\r\n'
    b'Connection: close\r\nRetry-After: 3\r\nCache-Control: no-store\r\n'
    b'Content-Type: application/json\r\nX-Content-Type-Options: nosniff\r\n'
    + f'Content-Length: {len(BUSY_BODY)}\r\n\r\n'.encode('ascii')
    + BUSY_BODY
)


class BoundedHTTPServer(ThreadingHTTPServer):
    request_queue_size = 64

    def __init__(self, *args, **kwargs):
        self.slots = BoundedSemaphore(setting('TRAFFIC_HTTP_CONCURRENT', 24, 8, 64))
        super().__init__(*args, **kwargs)

    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(20)
        return sock, address

    def process_request(self, request, client_address):
        if not self.slots.acquire(blocking=False):
            try:
                request.settimeout(0.5)
                request.sendall(BUSY_RESPONSE)
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()
