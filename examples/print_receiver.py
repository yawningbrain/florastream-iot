"""Minimal receiver for testing the Pico W: prints every upload it gets.

Standard library only. Run it on a computer in the same network as the
Pico W, then point SERVER_URL in firmware/config.py at it:

    python examples/print_receiver.py            # listens on port 8000
    SERVER_URL = "http://<this-computer-ip>:8000/receive"

This is a stand-in for the real receiver, which forwards readings to Kafka.
"""

import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer


class ReadingsHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        try:
            records = json.loads(body)
        except ValueError:
            self.send_response(400)
            self.end_headers()
            return
        for record in records:
            print("{timestamp}  {sensor:<8} {converted_stats_mean:6.1f} {units}".format(**record))
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"OK")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    print("Listening on port {} (Ctrl+C to stop)".format(port))
    HTTPServer(("0.0.0.0", port), ReadingsHandler).serve_forever()
