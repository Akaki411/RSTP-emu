import cv2

from core.system import IS_WINDOWS, IS_LINUX


def list_camera_devices():
    if IS_WINDOWS:
        try:
            from pygrabber.dshow_graph import FilterGraph
            names = FilterGraph().get_input_devices()
            if names:
                return [(i, name) for i, name in enumerate(names)]
        except Exception:
            import traceback
            print("[CAM] Could not read device names, falling back to generic labels:")
            traceback.print_exc()
    elif IS_LINUX:
        import glob
        import re
        devices = []
        for path in sorted(glob.glob("/dev/video*")):
            m = re.search(r"(\d+)$", path)
            if not m:
                continue
            idx = int(m.group(1))
            cap = cv2.VideoCapture(idx, cv2.CAP_V4L2)
            ok = cap.isOpened()
            cap.release()
            if not ok:
                continue
            name = f"Camera {idx}"
            try:
                with open(f"/sys/class/video4linux/video{idx}/name") as f:
                    name = f.read().strip() or name
            except OSError:
                pass
            devices.append((idx, name))
        return devices
    return []
