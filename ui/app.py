import tkinter as tk
from tkinter import ttk

from core.streamer import Streamer
from core.rtsp_server import RTSPServer
from core.genicam_server import GenICamServer
from pages.preview_page import PreviewPage
from pages.settings_page import SettingsPage
from ui.source_controller import SourceController
from ui.style import setup_style


class App:
    def __init__(self, root, config, log_capture=None):
        self.root = root
        self.root.title("RTSP IP Camera Emulator")
        self.config = config
        self.log_capture = log_capture

        setup_style(root)
        self.root.geometry(f"{config.get('frame_width', 640)}x{config.get('frame_height', 480)}")

        self.streamer = Streamer(config)
        self.sources = SourceController(self.streamer)

        self.active_protocol = None
        self.active_server = None

        self.notebook = ttk.Notebook(root)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        self.rtsp_page = PreviewPage(self.notebook, self.streamer, config, log_capture, self.sources, "rtsp")
        self.gige_page = PreviewPage(self.notebook, self.streamer, config, log_capture, self.sources, "gige")
        self.settings_page = SettingsPage(self.notebook, config, self.apply_settings)
        self.notebook.add(self.rtsp_page, text="RTSP")
        self.notebook.add(self.gige_page, text="GigE Vision / GenICam")
        self.notebook.add(self.settings_page, text="Settings")

        self.streamer.start()
        self.sources.populate()

        self.rtsp_page.start_render()
        self.gige_page.start_render()

        self.notebook.select(self.rtsp_page)
        self.set_active_protocol("rtsp")
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _make_server(self, name):
        if name == "rtsp":
            return RTSPServer(self.streamer)
        if name == "gige":
            return GenICamServer(self.streamer)
        return None

    def set_active_protocol(self, name):
        if name == self.active_protocol:
            return
        if self.active_server is not None:
            self.active_server.stop()
            self.active_server = None
        self.active_server = self._make_server(name)
        if self.active_server is not None:
            self.active_server.start()
        self.active_protocol = name
        print(f"[APP] Active protocol: {name}")

    def _on_tab_changed(self, event=None):
        selected = self.notebook.select()
        if selected == str(self.rtsp_page):
            self.set_active_protocol("rtsp")
        elif selected == str(self.gige_page):
            self.set_active_protocol("gige")

    def apply_settings(self, values):
        http_port_changed = values.get("http_port") != self.config.get("http_port")
        self.config.update(values)
        self.streamer.apply_config(
            values["frame_width"],
            values["frame_height"],
            values["fps"],
            values["native_resolution"],
            http_port_changed,
        )
        if self.active_server is not None:
            self.active_server.stop()
            self.active_server = self._make_server(self.active_protocol)
            self.active_server.start()
        print("[CFG] Settings applied")

    def on_close(self):
        self.rtsp_page.stop()
        self.gige_page.stop()
        if self.active_server is not None:
            self.active_server.stop()
        self.streamer.stop()
        self.root.destroy()
