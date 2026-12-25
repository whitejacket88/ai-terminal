"""One tab's program on a real pseudo-terminal."""
from __future__ import annotations

import fcntl
import os
import pty
import signal
import struct
import subprocess
import termios

from PyQt6.QtCore import QObject, QSocketNotifier, QTimer, pyqtSignal

HIGH, LOW = 1_000_000, 200_000   # bytes the page hasn't drawn yet: stop reading above HIGH, go on below LOW


# Started with "&", the app inherits "ignore Ctrl+C", and so would every program in it.
for _s in (signal.SIGINT, signal.SIGQUIT):
    if signal.getsignal(_s) is signal.SIG_IGN:
        signal.signal(_s, signal.SIG_DFL)

class PtySession(QObject):
    output = pyqtSignal(bytes)
    exited = pyqtSignal(int)

    def __init__(self, argv: list[str], cwd: str, env: dict, cols: int, rows: int, parent=None):
        super().__init__(parent)
        self._out = bytearray()
        self._unacked = 0
        self._done = False
        master, slave = pty.openpty()
        self._set_size(master, cols, rows)
        try:    # setsid -c gives the program its own session with this terminal, and keeps the process id
            self._proc = subprocess.Popen(["setsid", "-c", *argv], cwd=cwd if os.path.isdir(cwd) else "/", env=env,
                                          stdin=slave, stdout=slave, stderr=slave)
        except OSError:
            os.close(master)
            os.close(slave)
            raise
        os.close(slave)
        self.pid, self.fd = self._proc.pid, master
        os.set_blocking(master, False)
        self._r = QSocketNotifier(master, QSocketNotifier.Type.Read, self)
        self._r.activated.connect(self._read)
        self._w = QSocketNotifier(master, QSocketNotifier.Type.Write, self)
        self._w.setEnabled(False)
        self._w.activated.connect(self._flush)

    @staticmethod
    def _set_size(fd: int, cols: int, rows: int) -> None:
        fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", max(2, rows), max(2, cols), 0, 0))

    def resize(self, cols: int, rows: int) -> None:
        if not self._done:
            self._set_size(self.fd, cols, rows)

    def _read(self) -> None:
        try:
            data = os.read(self.fd, 65536)
        except BlockingIOError:
            return
        except OSError:
            data = b""          # EIO: the program ended
        if not data:
            return self._finish()
        self._unacked += len(data)
        if self._unacked > HIGH:
            self._r.setEnabled(False)
        self.output.emit(data)

    def ack(self, n: int) -> None:
        self._unacked = max(0, self._unacked - n)
        if self._unacked < LOW and not self._done:
            self._r.setEnabled(True)

    def write(self, data: bytes) -> None:
        if not self._done:
            self._out += data
            self._flush()

    def _flush(self) -> None:
        try:
            while self._out:
                del self._out[:os.write(self.fd, self._out[:4096])]
        except BlockingIOError:
            pass
        except OSError:
            self._out.clear()
        self._w.setEnabled(bool(self._out))

    def _finish(self) -> None:
        if self._done:
            return
        self._done = True
        self._r.setEnabled(False)
        self._w.setEnabled(False)
        os.close(self.fd)
        self._reap(20)

    def _reap(self, tries: int) -> None:
        """The terminal is closed; the program itself may take a moment longer to end."""
        if self._proc.poll() is not None:
            return self.exited.emit(self._proc.returncode)
        if tries == 0:
            self._signal(signal.SIGKILL)
        QTimer.singleShot(100, lambda: self._reap(tries - 1))

    def _signal(self, sig: int) -> None:
        try:
            os.killpg(self.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass

    def busy(self) -> bool:
        """Is something other than the shell itself in the foreground?"""
        try:
            return not self._done and os.tcgetpgrp(self.fd) != self.pid
        except OSError:
            return False

    def cwd(self) -> str:
        try:
            return os.readlink(f"/proc/{self.pid}/cwd")
        except OSError:
            return os.path.expanduser("~")

    def close(self) -> None:
        if not self._done:
            self._signal(signal.SIGHUP)
            self._finish()      # closing our end also hangs up whatever is in the foreground
