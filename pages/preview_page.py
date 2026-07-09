import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cv2

from core.imaging import letterbox
from data.config import OPEN_VIDEO_LABEL, OPEN_IMAGE_LABEL

_FONT = cv2.FONT_HERSHEY_SIMPLEX


class PreviewPage(tk.Frame):
    RENDER_MS = 40

    def __init__(self, notebook, streamer, config, log_capture, sources, protocol_label):
        super().__init__(notebook, bg="black")
        self.notebook = notebook
        self.streamer = streamer
        self.config = config
        self.log_capture = log_capture
        self.sources = sources
        self.protocol_label = protocol_label

        self.video_label = tk.Label(self, bg="black", bd=0, highlightthickness=0)
        self.video_label.pack(fill=tk.BOTH, expand=True)
        self.video_label.bind("<Configure>", self._on_resize)

        self.source_selector = ttk.Combobox(self, state="readonly", width=30, style="Dark.TCombobox")
        self.source_selector.place(relx=1.0, rely=0.0, anchor="ne", x=-10, y=10)
        self.source_selector.bind("<<ComboboxSelected>>", self._on_select)

        self.preview_size = (config.get("frame_width", 640), config.get("frame_height", 480))
        self._shown_seq = -1
        self._shown_size = None
        self._photo = None
        self._alive = True

        self.sources.add_listener(self._sync_sources)

    def _sync_sources(self, values, current):
        self.source_selector["values"] = values
        if current:
            self.source_selector.set(current)

    def _on_select(self, event=None):
        selected = self.source_selector.get()
        if selected == OPEN_VIDEO_LABEL:
            self._browse("file", "Select video file",
                         [("Video files", "*.mp4 *.avi *.mkv *.mov *.webm *.flv *.wmv *.m4v *.mpg *.mpeg"),
                          ("All files", "*.*")])
            return
        if selected == OPEN_IMAGE_LABEL:
            self._browse("image", "Select image file",
                         [("Image files", "*.jpg *.jpeg *.png *.bmp *.tiff *.tif *.webp"),
                          ("All files", "*.*")])
            return
        if not self.sources.activate(selected):
            messagebox.showerror("Invalid image", f"Could not load image:\n{selected}")

    def _browse(self, kind, title, filetypes):
        path = filedialog.askopenfilename(title=title, filetypes=filetypes)
        if not path:
            self.source_selector.set(self.sources.current_source_name)
            return
        if not self.sources.add_file(kind, path):
            messagebox.showerror("Invalid image", f"Could not load image file:\n{path}")

    def _on_resize(self, event):
        if event.width > 1 and event.height > 1:
            self.preview_size = (event.width, event.height)

    def start_render(self):
        self.after(0, self._render)

    def stop(self):
        self._alive = False

    def _is_visible(self):
        try:
            return self.notebook.select() == str(self)
        except tk.TclError:
            return False

    def _render(self):
        if not self._alive:
            return
        if self._is_visible():
            self.streamer.update_bitrate()
            seq, frame = self.streamer.snapshot()
            if frame is not None and (seq != self._shown_seq or self.preview_size != self._shown_size):
                self._shown_seq = seq
                self._shown_size = self.preview_size
                self._show(self._compose(frame))
        self.after(self.RENDER_MS, self._render)

    def _compose(self, frame):
        w, h = self.preview_size
        disp = letterbox(frame, w, h)
        if disp is frame:
            disp = frame.copy()
        self._draw_overlay(disp, frame.shape[:2])
        return disp

    def _text(self, img, s, x, y):
        cv2.putText(img, s, (x + 1, y + 1), _FONT, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
        cv2.putText(img, s, (x, y), _FONT, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

    def _draw_overlay(self, img, source_shape):
        ih, iw = img.shape[:2]
        fh, fw = source_shape
        clients, bitrate = self.streamer.stats()

        top_lines = [
            self._endpoint(),
            f"{self.streamer.fps} FPS | {fw}x{fh} | {bitrate} kbps",
            f"Clients: {clients}",
        ]
        y = 22
        for line in top_lines:
            self._text(img, line, 8, y)
            y += 22

        logs = self.log_capture.get_lines()[-8:] if self.log_capture else []
        ly = ih - 8 - 18 * (len(logs) - 1) if logs else ih
        for line in logs:
            self._text(img, line, 8, ly)
            ly += 18

    def _endpoint(self):
        if self.protocol_label == "gige":
            return f"GigE Vision / GenICam | GVCP udp:{self.config.get('gige_port', 3956)}"
        port = self.config.get("rtsp_port", 8554)
        path = self.config.get("rtsp_path", "/")
        return f"rtsp://localhost:{port}{path}"

    def _show(self, bgr):
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        h, w = rgb.shape[:2]
        ppm = b"P6 %d %d 255 " % (w, h) + rgb.tobytes()
        photo = tk.PhotoImage(data=ppm, format="ppm")
        self.video_label.configure(image=photo)
        self._photo = photo
