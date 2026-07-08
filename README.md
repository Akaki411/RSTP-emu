 # RTSP IP Camera Emulator

![Python](https://img.shields.io/badge/Python-3.13-blue)
![License](https://img.shields.io/badge/License-GPL_2.0-lightgrey)

A lightweight desktop tool that turns your computer's webcam into an RTSP IP
camera.

## Features

- **Two streaming protocols** — **RTSP** and **GigE Vision**, selected by the
  active tab. The stream sources, resolution, FPS and native-resolution options
  are shared between both.
- **Webcam** — re-streams any local camera.
- **Video file** — pick a video file from the source dropdown; streamed in an
  endless **loop**.
- **Image file** — pick a still image; streamed continuously at the configured
  **resolution** and **FPS**.
- **HTTP server source** — POST an image and it is streamed like a still.
- **Native resolution** — optional toggle to stream sources at their original
  size instead of the configured width/height.
- **Windows and Linux** support

## Requirements

- Windows or Linux
- Python 3.10+
- A webcam

On Linux, camera access uses **V4L2**, so the kernel `v4l2` driver must be
present (it normally is). Tkinter must also be available — on Debian/Ubuntu
install it with `sudo apt install python3-tk`.

## Installation

Download latest version from [release page](https://github.com/Akaki411/RTSP-emu/releases)

## Dev installation

Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
```

Linux (bash):

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Or use ready-made scripts from the **`scripts/`** folder.

## Usage

```bash
python main.py
```

### Protocols and tabs

The **RTSP** and **GigE Vision** tabs each show the live preview and select the
active protocol: whichever of the two tabs is open, that protocol is streaming.
Switching between them stops the previous protocol and starts the new one.
Opening the **Settings** tab does **not** stop the current stream — transmission
only changes when you switch between the two protocol tabs.

Connect any RTSP client to the stream, for example with VLC or `ffplay`:

```bash
ffplay rtsp://localhost:8554/
```

### GigE Vision

On the **GigE Vision** tab the app acts as a GigE Vision device: it answers
**GVCP** discovery/control on UDP `3956` (configurable) and streams frames over
**GVSP** as `RGB8` (leader / payload / trailer packets). A GigE Vision controller
can discover it, set the stream destination and start acquisition; alternatively
set a **stream target host/port** in Settings to push GVSP directly without a
controller. Per-frame resolution, FPS and native mode are shared with RTSP.

### HTTP image source

Select **HTTP server** from the source dropdown to start an HTTP server (port is
set in **Settings → HTTP image server**, default `8080`). POST an image to it as
`multipart/form-data` with a field named `img`; the most recently received image
is streamed over RTSP just like a still. Example with `curl`:

```bash
curl -F "img=@picture.jpg" http://localhost:8080/
```

### Settings

Settings apply for the current session only and reset to defaults on restart.
The **Native resolution** toggle streams the source at its original size and
disables the width/height fields. Note that a single frame whose JPEG exceeds
the RTP packet limit (~64 KB) is dropped, so very large native frames may not
stream — lower the resolution or turn native mode off in that case.

## Project structure

```
main.py                  entry point
core/                    stream processing
  streamer.py            capture loop, source management, JPEG encode cache, stats
  rtsp_server.py         RTSP server and RTP streaming (UDP / TCP interleaved)
  gige_server.py         GigE Vision server (GVCP control + GVSP streaming)
  http_server.py         HTTP image intake server
  camera.py              camera device enumeration
  imaging.py             letterbox / resize helpers
  system.py              OS flags and OpenCV camera backend
data/                    configuration and data
  config.py              default settings and source labels
pages/                   interface panels
  preview_page.py        live preview, source selector, overlay (one per protocol)
  settings_page.py       scrollable settings form (RTSP / GigE / video / HTTP areas)
ui/                      interface shell
  app.py                 main window: protocol tabs, wiring, apply/close
  source_controller.py   shared source list/selection across protocol tabs
  widgets.py             ScrollableFrame
  style.py               ttk styling
  resources.py           resource path resolution
  logcapture.py          stdout capture for the on-screen log overlay
resources/               logo / icon
scripts/                 build and run helpers
```

## Building a standalone executable

The project ships build scripts (in `scripts/`) that set up a virtual
environment, install dependencies and compile `main.py` into a single
portable binary with [Nuitka](https://nuitka.net/):

```bash
# Windows
scripts\build-windows.bat

# Linux
chmod +x scripts/build-linux.sh
./scripts/build-linux.sh
```

The first run downloads the required Nuitka toolchain. A C compiler is needed
(MSVC on Windows; `gcc` on Linux)


## License

This project is licensed under the **GNU GPL V2.0**. See the [LICENSE](LICENSE)
