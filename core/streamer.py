import time
import threading

import cv2
import numpy as np

from core.system import camera_backend
from core.imaging import letterbox
from core.http_server import HTTPImageServer


class Streamer:
    def __init__(self, config):
        self.config = config
        self.width = config.get("frame_width", 640)
        self.height = config.get("frame_height", 480)
        self.fps = config.get("fps", 30)
        self.native_resolution = bool(config.get("native_resolution", False))
        self.jpeg_quality = 70

        self.running = False

        self.cap = None
        self.cap_lock = threading.Lock()
        self.static_image = None
        self._need_static = False
        self.http_image = None
        self.http_lock = threading.Lock()
        self._http_dirty = False
        self.http_server = None

        self.source_kind = "camera"
        self.source_value = None
        self.source_fps = self.fps
        self.current_camera_index = config.get("default_camera_index", 0)
        self.current_image_path = None

        self.latest_frame = None
        self.frame_lock = threading.Lock()
        self._frame_seq = 0

        self._encode_lock = threading.Lock()
        self._encoded_seq = -1
        self._encoded_jpeg = None
        self._encoded_shape = (0, 0)

        self.client_count = 0
        self.client_lock = threading.Lock()
        self.bytes_sent = 0
        self.bytes_lock = threading.Lock()
        self.bitrate_kbps = 0
        self._last_bitrate_time = time.time()
        self._last_bytes = 0
        self._last_oversize_warn = 0

        self._thread = None

    def start(self):
        self.running = True
        self._thread = threading.Thread(target=self._run_capture, daemon=True)
        self._thread.start()

    def stop(self):
        self.running = False
        self.stop_http_server()
        with self.cap_lock:
            if self.cap is not None:
                self.cap.release()
                self.cap = None

    def set_source(self, kind, value):
        with self.cap_lock:
            if self.cap is not None:
                self.cap.release()
                self.cap = None
            self.static_image = None
            self.stop_http_server()

            if kind == "camera":
                self.cap = cv2.VideoCapture(value, camera_backend())
                self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
                self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
                self.source_fps = self.fps
                self.current_camera_index = value
            elif kind == "image":
                self.static_image = self._load_image(value)
                if self.static_image is None:
                    print(f"[IMG] Could not load image '{value}'")
                self._need_static = True
                self.source_fps = self.fps
                self.current_image_path = value
            elif kind == "http":
                with self.http_lock:
                    self.http_image = None
                    self._http_dirty = False
                self.source_fps = self.fps
                self.start_http_server()
            else:
                self.cap = cv2.VideoCapture(value)
                file_fps = self.cap.get(cv2.CAP_PROP_FPS)
                self.source_fps = file_fps if file_fps and file_fps > 0 else self.fps

            self.source_kind = kind
            self.source_value = value

    def _load_image(self, path):
        try:
            data = np.fromfile(path, dtype=np.uint8)
        except Exception:
            return None
        if data.size == 0:
            return None
        return cv2.imdecode(data, cv2.IMREAD_COLOR)

    def apply_config(self, width, height, fps, native_resolution, http_port_changed):
        self.width = width
        self.height = height
        self.fps = max(1, fps)
        self.native_resolution = native_resolution
        if self.source_kind == "camera":
            self.source_fps = self.fps
        self.mark_dirty()
        if self.source_kind == "camera":
            self.set_source("camera", self.source_value)
        elif self.source_kind == "http" and http_port_changed:
            self.set_source("http", None)

    def mark_dirty(self):
        self._need_static = True
        with self.http_lock:
            self._http_dirty = True

    def start_http_server(self):
        self.stop_http_server()
        port = self.config.get("http_port", 8080)
        self.http_server = HTTPImageServer(self, port)
        self.http_server.start()

    def stop_http_server(self):
        if self.http_server is not None:
            self.http_server.stop()
            self.http_server = None

    def set_http_frame(self, frame):
        with self.http_lock:
            self.http_image = frame
            self._http_dirty = True
        h, w = frame.shape[:2]
        print(f"[HTTP] Received image {w}x{h}")

    def _run_capture(self):
        while self.running:
            frame = None
            produced = False
            with self.cap_lock:
                kind = self.source_kind
                if kind == "image":
                    if self._need_static and self.static_image is not None:
                        frame = self.static_image
                        self._need_static = False
                        produced = True
                elif kind == "http":
                    with self.http_lock:
                        if self._http_dirty and self.http_image is not None:
                            frame = self.http_image
                            self._http_dirty = False
                            produced = True
                elif self.cap is not None and self.cap.isOpened():
                    ret, read = self.cap.read()
                    if ret:
                        frame = read
                        produced = True
                    elif kind == "file":
                        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)

            if produced and frame is not None:
                if not self.native_resolution:
                    frame = letterbox(frame, self.width, self.height)
                with self.frame_lock:
                    self.latest_frame = frame
                    self._frame_seq += 1

            if kind in ("image", "http"):
                time.sleep(0.05)
            else:
                time.sleep(1.0 / max(1.0, self.source_fps))

    def snapshot(self):
        with self.frame_lock:
            return self._frame_seq, self.latest_frame

    def get_jpeg(self):
        with self.frame_lock:
            seq = self._frame_seq
            frame = self.latest_frame
        if frame is None:
            return None
        with self._encode_lock:
            if seq != self._encoded_seq or self._encoded_jpeg is None:
                ok, encoded = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), self.jpeg_quality])
                if not ok:
                    return None
                self._encoded_jpeg = encoded.tobytes()
                self._encoded_shape = frame.shape[:2]
                self._encoded_seq = seq
            return self._encoded_seq, self._encoded_jpeg, self._encoded_shape

    def client_connected(self):
        with self.client_lock:
            self.client_count += 1

    def client_disconnected(self):
        with self.client_lock:
            self.client_count -= 1

    def add_sent_bytes(self, n):
        with self.bytes_lock:
            self.bytes_sent += n

    def warn_oversize(self, size, limit):
        now = time.time()
        if now - self._last_oversize_warn > 3.0:
            self._last_oversize_warn = now
            print(f"[RTP] Frame too large to send ({size} > {limit} bytes); "
                  "lower the resolution or disable native mode.")

    def update_bitrate(self):
        now = time.time()
        elapsed = now - self._last_bitrate_time
        if elapsed >= 1.0:
            with self.bytes_lock:
                sent = self.bytes_sent
            self.bitrate_kbps = int((sent - self._last_bytes) * 8 / elapsed / 1000)
            self._last_bytes = sent
            self._last_bitrate_time = now

    def stats(self):
        with self.client_lock:
            clients = self.client_count
        return clients, self.bitrate_kbps
