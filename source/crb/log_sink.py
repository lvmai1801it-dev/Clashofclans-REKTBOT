"""Forward console output to the GUI a line at a time."""
import datetime
import threading

from PySide6.QtCore import QObject, Signal


class LogSink(QObject):
    """sys.stdout replacement: every print() of the GUI and the bot arrives here, line by line."""
    line = Signal(str)

    def __init__(self, passthrough=None):
        super().__init__()
        self._buf = ''
        self._lock = threading.Lock()
        self._passthrough = passthrough

    def write(self, text):
        if self._passthrough:
            try:
                self._passthrough.write(text)
            except Exception:
                pass
        got = self._lock.acquire(timeout=1.0)        # never block forever on a lock (see BotWorker.stop)
        try:
            self._buf += text
            *lines, self._buf = self._buf.split('\n')
        finally:
            if got:
                self._lock.release()
        for ln in lines:
            if ln.strip():
                self.line.emit(f'{datetime.datetime.now():%H:%M:%S}  {ln.rstrip()}')

    def flush(self):
        pass

    @property
    def encoding(self):
        return 'utf-8'
