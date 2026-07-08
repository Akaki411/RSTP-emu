import os

import cv2

from core.system import camera_backend
from core.camera import list_camera_devices
from data.config import OPEN_VIDEO_LABEL, OPEN_IMAGE_LABEL, HTTP_SOURCE_LABEL


class SourceController:
    def __init__(self, streamer):
        self.streamer = streamer
        self.source_map = {}
        self.video_files = []
        self.image_files = []
        self.current_source_name = ""
        self._listeners = []

    def add_listener(self, callback):
        self._listeners.append(callback)

    def values(self):
        return list(self.source_map.keys()) + [OPEN_VIDEO_LABEL, OPEN_IMAGE_LABEL]

    def _notify(self):
        values = self.values()
        for callback in self._listeners:
            callback(values, self.current_source_name)

    def populate(self):
        available = list_camera_devices()

        if not available:
            for i in range(4):
                c = cv2.VideoCapture(i, camera_backend())
                if c.isOpened():
                    available.append((i, f"Camera {i}"))
                    c.release()

        if not available:
            available = [(self.streamer.current_camera_index, f"Camera {self.streamer.current_camera_index}")]

        self.source_map = {}
        for idx, name in available:
            self.source_map[name] = ("camera", idx)
        for label, path in self.video_files:
            self.source_map[label] = ("file", path)
        for label, path in self.image_files:
            self.source_map[label] = ("image", path)
        self.source_map[HTTP_SOURCE_LABEL] = ("http", None)

        default_name = next(
            (n for n, (k, v) in self.source_map.items()
             if k == "camera" and v == self.streamer.current_camera_index),
            None,
        )
        if default_name is None:
            default_name = next(iter(self.source_map))
        self.activate(default_name)
        print(f"[CAM] Detected cameras: {[n for n, (k, _) in self.source_map.items() if k == 'camera']}")

    def activate(self, name):
        entry = self.source_map.get(name)
        if not entry:
            return True
        kind, value = entry
        self.streamer.set_source(kind, value)
        self.current_source_name = name
        if kind == "camera":
            print(f"[SRC] Camera: {name}")
        elif kind == "image":
            print(f"[SRC] Static image: {name}")
        elif kind == "http":
            print("[SRC] HTTP intake: waiting for POSTed images")
        else:
            print(f"[SRC] Looping video file: {name}")
        self._notify()
        return not (kind == "image" and self.streamer.static_image is None)

    def add_file(self, kind, path):
        files_list = self.image_files if kind == "image" else self.video_files
        label = os.path.basename(path)
        if label in self.source_map and self.source_map[label] != (kind, path):
            label = f"{label}  [{path}]"
        if not any(p == path for _, p in files_list):
            files_list.append((label, path))
        self.source_map[label] = (kind, path)
        return self.activate(label)
