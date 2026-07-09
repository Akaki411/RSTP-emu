 # RTSP IP Camera Emulator

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![License](https://img.shields.io/badge/License-GPL_2.0-lightgrey)

A portable desktop tool that turns your computer's webcam into an RTSP IP or GigE Vision camera.

## Features

- **Two protocol modes** — **RTSP** or a combined **GigE Vision / GenICam** mode
- **Webcam mode** — re-streams any local camera.
- **Video file mode** — pick a video file from the source dropdown; streamed in an
  endless **loop**.
- **Image file mode** — pick a still image; streamed continuously at the configured
  **resolution** and **FPS**.
- **HTTP server source** — POST an image and it is streamed like a still.

## Requirements

- Windows or Linux
- Python 3.10+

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

The **RTSP** and **GigE Vision / GenICam** tabs each show the live preview and
select the active protocol: whichever protocol tab is open, that protocol is
streaming. Switching between them stops the previous protocol and starts the new
one. Opening the **Settings** tab does **not** stop the current stream —
transmission only changes when you switch between the protocol tabs.

Connect any RTSP client to the stream, for example with VLC or `ffplay`:

```bash
ffplay rtsp://localhost:8554/
```

### GigE Vision / GenICam

GenICam is not a transport of its own — it is the *generic feature-description*
standard that runs **on top of** GigE Vision. Because they belong together, they
share one tab. On the **GigE Vision / GenICam** tab the app is a single device
that is both at once:

- **GigE Vision transport** — answers **GVCP** discovery/control on UDP `3956`
  (configurable) and streams frames over **GVSP** as `RGB8` (leader / payload /
  trailer packets). A controller can discover it, set the stream destination and
  start acquisition; alternatively set a **stream target host/port** in Settings
  to push GVSP directly without a controller.
- **GenICam feature layer** — additionally serves a **GenApi feature XML**
  (advertised through the bootstrap URL register and retrieved over GVCP
  `READMEM`) describing named features such as `Width`, `Height`, `PixelFormat`,
  `PayloadSize`, `AcquisitionMode` and the `AcquisitionStart` / `AcquisitionStop`
  commands, so any GenICam / GenTL consumer (Aravis, Harvester, vendor SDKs) can
  enumerate and read them by name.

Per-frame resolution, FPS and native mode are shared with RTSP.

### HTTP image source

Select **HTTP server** from the source dropdown to start an HTTP server (port is
set in **Settings → HTTP image server**, default `8080`). POST an image to it as
`multipart/form-data` with a field named `img`; the most recently received image
is streamed just like a still. Example with `curl`:

```bash
curl -F "img=@picture.jpg" http://localhost:8080/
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
