import tkinter as tk
from tkinter import ttk, messagebox

from data.config import DEFAULT_SETTINGS
from ui.widgets import ScrollableFrame


class SettingsPage(ttk.Frame):
    def __init__(self, notebook, config, on_apply):
        super().__init__(notebook)
        self.config = config
        self.on_apply = on_apply
        self.vars = {}
        self.entries = {}

        scroller = ScrollableFrame(self)
        scroller.pack(fill=tk.BOTH, expand=True)

        container = ttk.Frame(scroller.interior, padding=16)
        container.pack(anchor="nw", fill=tk.X)

        rtsp_frame = ttk.LabelFrame(container, text="RTSP server", padding=12)
        rtsp_frame.pack(anchor="nw", fill=tk.X)
        self._add_entry(rtsp_frame, 0, "RTSP port", "rtsp_port")
        self._add_entry(rtsp_frame, 1, "RTSP path", "rtsp_path")
        self.tcp_var = tk.BooleanVar(
            value=bool(self.config.get("tcp_interleaved", DEFAULT_SETTINGS.get("tcp_interleaved", True)))
        )
        ttk.Checkbutton(
            rtsp_frame,
            text="TCP interleaved (stream RTP over the RTSP connection)",
            variable=self.tcp_var,
        ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(6, 0))

        gige_frame = ttk.LabelFrame(container, text="GigE Vision / GenICam", padding=12)
        gige_frame.pack(anchor="nw", fill=tk.X, pady=(12, 0))
        self._add_entry(gige_frame, 0, "GVCP port", "gige_port")
        self._add_entry(gige_frame, 1, "GVSP packet size", "gige_packet_size")
        self._add_entry(gige_frame, 2, "Stream target host", "gige_stream_host")
        self._add_entry(gige_frame, 3, "Stream target port", "gige_stream_port")
        ttk.Label(
            gige_frame,
            text="Acts as a GigE Vision device that also serves a GenApi feature XML.\n"
                 "Leave the stream target empty to wait for a controller (GVCP),\n"
                 "or set host/port to push GVSP directly.",
            foreground="#666666",
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))

        video_frame = ttk.LabelFrame(container, text="Video stream", padding=12)
        video_frame.pack(anchor="nw", fill=tk.X, pady=(12, 0))
        self._add_entry(video_frame, 0, "Default camera index", "default_camera_index")
        self._add_entry(video_frame, 1, "Frame width", "frame_width")
        self._add_entry(video_frame, 2, "Frame height", "frame_height")
        self._add_entry(video_frame, 3, "FPS", "fps")
        self.native_var = tk.BooleanVar(
            value=bool(self.config.get("native_resolution", DEFAULT_SETTINGS.get("native_resolution", False)))
        )
        ttk.Checkbutton(
            video_frame,
            text="Native resolution (stream the original image size)",
            variable=self.native_var,
            command=self._update_native_state,
        ).grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))

        http_frame = ttk.LabelFrame(container, text="HTTP image server", padding=12)
        http_frame.pack(anchor="nw", fill=tk.X, pady=(12, 0))
        self._add_entry(http_frame, 0, "HTTP port", "http_port")
        ttk.Label(
            http_frame,
            text="Pick the \"HTTP server\" source, then POST an image as\n"
                 "multipart/form-data with a field named 'img' to that port.",
            foreground="#666666",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(6, 0))

        ttk.Button(container, text="Apply", command=self._apply).pack(anchor="nw", pady=(16, 0))
        ttk.Label(
            container,
            text="Settings apply for the current session only and reset to defaults on restart.",
            foreground="#666666",
        ).pack(anchor="nw", pady=(8, 0))

        self._update_native_state()

    def _add_entry(self, parent, row, label, key):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=4, padx=(0, 12))
        var = tk.StringVar(value=str(self.config.get(key, DEFAULT_SETTINGS.get(key, ""))))
        entry = ttk.Entry(parent, textvariable=var, width=24)
        entry.grid(row=row, column=1, sticky="w", pady=4)
        self.vars[key] = var
        self.entries[key] = entry

    def _update_native_state(self):
        state = "disabled" if self.native_var.get() else "normal"
        for key in ("frame_width", "frame_height"):
            entry = self.entries.get(key)
            if entry is not None:
                entry.configure(state=state)

    def _apply(self):
        try:
            values = {
                "rtsp_port": int(self.vars["rtsp_port"].get()),
                "default_camera_index": int(self.vars["default_camera_index"].get()),
                "frame_width": int(self.vars["frame_width"].get()),
                "frame_height": int(self.vars["frame_height"].get()),
                "fps": max(1, int(self.vars["fps"].get())),
                "http_port": int(self.vars["http_port"].get()),
                "gige_port": int(self.vars["gige_port"].get()),
                "gige_packet_size": max(576, int(self.vars["gige_packet_size"].get())),
                "gige_stream_port": int(self.vars["gige_stream_port"].get() or 0),
            }
        except ValueError:
            messagebox.showerror("Invalid settings", "Ports, indices and sizes must be integers.")
            return

        path = self.vars["rtsp_path"].get().strip() or "/"
        if not path.startswith("/"):
            path = "/" + path
        values["rtsp_path"] = path
        values["gige_stream_host"] = self.vars["gige_stream_host"].get().strip()
        values["tcp_interleaved"] = bool(self.tcp_var.get())
        values["native_resolution"] = bool(self.native_var.get())

        self.on_apply(values)
