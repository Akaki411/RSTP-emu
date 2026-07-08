import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np


def extract_multipart_field(body, boundary, field_name):
    delimiter = b'--' + boundary
    target = b'name="' + field_name + b'"'
    for part in body.split(delimiter):
        if part[:2] == b'\r\n':
            part = part[2:]
        header_blob, sep, content = part.partition(b'\r\n\r\n')
        if not sep:
            continue
        if target in header_blob.lower():
            if content.endswith(b'\r\n'):
                content = content[:-2]
            return content
    return None


class ImageIntakeHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _reply(self, code, message):
        data = (message + "\n").encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def do_GET(self):
        self._reply(200, "POST an image as multipart/form-data with a field named 'img'.")

    def do_POST(self):
        ctype = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ctype or "boundary=" not in ctype:
            self._reply(400, "Expected multipart/form-data with a field named 'img'.")
            return

        boundary = ctype.split("boundary=", 1)[1].split(";", 1)[0].strip().strip('"')
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if length <= 0:
            self._reply(400, "Empty request body.")
            return

        body = self.rfile.read(length)
        img_bytes = extract_multipart_field(body, boundary.encode("utf-8"), b"img")
        if not img_bytes:
            self._reply(400, "No 'img' field found in the form data.")
            return

        arr = np.frombuffer(img_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            self._reply(400, "The 'img' field could not be decoded as an image.")
            return

        self.server.streamer.set_http_frame(frame)
        self._reply(200, "OK")


class HTTPImageServer:
    def __init__(self, streamer, port):
        self.streamer = streamer
        self.port = port
        self.httpd = None
        self.thread = None

    def start(self):
        try:
            self.httpd = ThreadingHTTPServer(("0.0.0.0", self.port), ImageIntakeHandler)
        except Exception as e:
            print(f"[HTTP] Could not start image server on port {self.port}: {e}")
            self.httpd = None
            return
        self.httpd.streamer = self.streamer
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        print(f"[HTTP] Image intake server on http://localhost:{self.port}/ (POST field 'img')")

    def stop(self):
        if self.httpd is not None:
            try:
                self.httpd.shutdown()
                self.httpd.server_close()
            except Exception:
                pass
            print(f"[HTTP] Image intake server on port {self.port} stopped")
        self.httpd = None
        self.thread = None
