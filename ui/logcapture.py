import threading
from collections import deque


class LogCapture:
    def __init__(self, stream, maxlines=12):
        self.stream = stream
        self.lines = deque(maxlen=maxlines)
        self.lock = threading.Lock()
        self._buffer = ""

    def write(self, text):
        if self.stream is not None:
            self.stream.write(text)
        with self.lock:
            self._buffer += text
            while "\n" in self._buffer:
                line, self._buffer = self._buffer.split("\n", 1)
                if line.strip():
                    self.lines.append(line)

    def flush(self):
        if self.stream is not None:
            self.stream.flush()

    def get_lines(self):
        with self.lock:
            return list(self.lines)
