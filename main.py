import sys
import tkinter as tk

from data.config import DEFAULT_SETTINGS
from ui.logcapture import LogCapture
from ui.resources import LOGO_PATH
from ui.app import App


def main():
    config_data = dict(DEFAULT_SETTINGS)

    log_capture = LogCapture(sys.stdout)
    sys.stdout = log_capture

    root = tk.Tk()
    try:
        root.app_icon = tk.PhotoImage(file=LOGO_PATH)
        root.iconphoto(True, root.app_icon)
    except Exception as e:
        print(f"[UI] Could not set app icon: {e}")

    App(root, config_data, log_capture)
    root.mainloop()


if __name__ == "__main__":
    main()
