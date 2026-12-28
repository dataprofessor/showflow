"""Benchmark a live, local Python documentation navigation with no credentials."""
import json
import pydoc
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread

from showflow import benchmark_browser


class Documentation(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/math.html", "/topics.html", "/pydoc_data/_pydoc.css"):
            self.send_error(404)
            return
        kind = "text/css" if self.path.endswith(".css") else "text/html"
        content = pydoc._url_handler(self.path, kind).encode()
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(content)


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 0), Documentation) as server:
        base = f"http://127.0.0.1:{server.server_port}"
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            result = benchmark_browser(
                base + "/math.html",
                [{"action": "snapshot", "delta": True}, {"action": "click", "target": "Topics"}],
                pages=[base + "/topics.html"],
                runs=5,
            )
            print(json.dumps(result, indent=2))
        finally:
            server.shutdown()
