import os
os.environ.setdefault("OPENSSL_ia32cap", "~0x200000200000000")
import socket
import select
import threading
import argparse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8899
HOP_HEADERS = {
    "host",
    "content-length",
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "transfer-encoding",
    "upgrade",
    "content-encoding",
}




def _get_ssl_version():
    try:
        import ssl
        return ssl.OPENSSL_VERSION
    except Exception as e:
        return f"Unavailable ({e})"


def _get_ca_bundle():
    try:
        import certifi
        return certifi.where()
    except Exception as e:
        return f"Unavailable ({e})"


class TLSProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    log_callback = None

    def do_GET(self):
        self._forward("GET")

    def do_POST(self):
        self._forward("POST")

    def do_PUT(self):
        self._forward("PUT")

    def do_DELETE(self):
        self._forward("DELETE")

    def do_PATCH(self):
        self._forward("PATCH")

    def do_HEAD(self):
        self._forward("HEAD")

    def do_OPTIONS(self):
        self._forward("OPTIONS")

    def do_CONNECT(self):
        """Standard HTTP CONNECT tunnel so apps configured with HTTP_PROXY work smoothly."""
        host_port = self.path
        if ":" in host_port:
            host, port_s = host_port.rsplit(":", 1)
            port = int(port_s)
        else:
            host, port = host_port, 443

        try:
            upstream = socket.create_connection((host, port), timeout=15)
        except Exception as e:
            self.send_error(502, f"CONNECT failed: {e}")
            return

        self.send_response(200, "Connection Established")
        self.end_headers()
        self._tunnel(self.connection, upstream)

    @staticmethod
    def _tunnel(client_sock, upstream_sock):
        sockets = [client_sock, upstream_sock]
        try:
            while True:
                readable, _, exceptional = select.select(sockets, [], sockets, 60)
                if exceptional or not readable:
                    break
                for sock in readable:
                    data = sock.recv(16384)
                    if not data:
                        return
                    target = upstream_sock if sock is client_sock else client_sock
                    target.sendall(data)
        except OSError:
            pass
        finally:
            try:
                upstream_sock.close()
            except OSError:
                pass

    def _forward(self, method):
        if self.path == "/health":
            body = (
                f"Win7 TLS 1.3 Sidekick OK\n"
                f"OpenSSL   : {_get_ssl_version()}\n"
                f"CA Bundle : {_get_ca_bundle()}\n"
                f"Prefix URL: http://{self.server.server_address[0]}:{self.server.server_address[1]}/https://example.com\n"
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(body)
            return

        target_url = self.path
        if not target_url.startswith("http://") and not target_url.startswith("https://"):
            target_url = target_url.lstrip("/")
        if not target_url.startswith("http://") and not target_url.startswith("https://"):
            msg = (
                "Win7 TLS 1.3 Sidekick\n"
                "Usage:\n"
                "  1) Prefix mode: http://127.0.0.1:8899/https://example.com/path\n"
                "  2) Health test: http://127.0.0.1:8899/health\n"
            ).encode("utf-8")
            self.send_response(400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(msg)
            return

        length = int(self.headers.get("Content-Length", 0))
        req_body = self.rfile.read(length) if length > 0 else None
        req_headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP_HEADERS}

        try:
            import requests
            import certifi
            resp = requests.request(
                method,
                target_url,
                headers=req_headers,
                data=req_body,
                verify=certifi.where(),
                timeout=25,
                allow_redirects=True,
            )
            content = resp.content if method != "HEAD" else b""
            self.send_response(resp.status_code)
            for k, v in resp.headers.items():
                if k.lower() not in HOP_HEADERS:
                    self.send_header(k, v)
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            if content:
                self.wfile.write(content)
        except Exception as e:
            msg = f"TLS Sidekick Error: {e}".encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(msg)))
            self.end_headers()
            if method != "HEAD":
                self.wfile.write(msg)

    def log_message(self, fmt, *args):
        line = f"[TLS Sidekick] {self.address_string()} - {fmt % args}"
        if callable(self.log_callback):
            self.log_callback(line)
        else:
            print(line, flush=True)


class TLSSidekickServer:
    """Embeddable background server wrapper for the Win7 Revival Hub GUI."""

    def __init__(self, host=DEFAULT_HOST, port=DEFAULT_PORT, log_callback=None):
        self.host = host
        self.port = int(port)
        self.log_callback = log_callback
        self._httpd = None
        self._thread = None

    @property
    def is_running(self):
        return self._httpd is not None and self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.is_running:
            return
        handler_cls = type(
            "BoundTLSProxyHandler",
            (TLSProxyHandler,),
            {"log_callback": staticmethod(self.log_callback) if self.log_callback else None},
        )
        self._httpd = ThreadingHTTPServer((self.host, self.port), handler_cls)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    def stop(self):
        if self._httpd:
            self._httpd.shutdown()
            self._httpd.server_close()
            self._httpd = None
            self._thread = None


def main():
    parser = argparse.ArgumentParser(description="Local TLS 1.3 Loopback & HTTP Proxy for Windows 7")
    parser.add_argument("--host", default=DEFAULT_HOST, help="Bind host (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="Bind port (default: 8899)")
    args = parser.parse_args()

    print("==============================================")
    print(" Win7 TLS 1.3 Sidekick v2.0")
    print(f" Listening : http://{args.host}:{args.port}")
    print(f" OpenSSL   : {_get_ssl_version()}")
    print(f" Certs     : {_get_ca_bundle()}")
    print(f" Test URL  : http://{args.host}:{args.port}/health")
    print(f" Proxy URL : http://{args.host}:{args.port}/https://example.com")
    print("==============================================", flush=True)

    server = ThreadingHTTPServer((args.host, args.port), TLSProxyHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down TLS Sidekick...")
        server.server_close()


if __name__ == "__main__":
    main()
