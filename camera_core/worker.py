import struct
import threading
import time
from contextlib import closing
from pathlib import Path

from .frames import frames, valid, SIZE


def simulated(path=None):
    if path:
        with Path(path).open('rb') as file:
            b = file.read(SIZE+1)
        if not valid(b):
            raise ValueError("Invalid replay")
        return b
    raw = [18400 + x*6 + y*5 for y in range(120) for x in range(160)]
    return (b'\x0c\x8c' + bytes(39050) + struct.pack('<19200H', *raw)
            + b'\x0c\x8e' + bytes(10))


class Worker:
    def __init__(self, source='usb', path=None):
        self.source = source
        self.sample = None if source == 'usb' else simulated(path)
        self.latest = None
        self.state = 'disconnected'
        self.info = {}
        self.errors = self.sequence = self.fps = 0
        self.error = ''
        self.stop = threading.Event()
        self.thread = None
        self.lock = threading.Lock()

    def connect(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.stop.clear()
            self.thread = threading.Thread(target=self.run)
            self.thread.start()

    def disconnect(self):
        with self.lock:
            self.stop.set()
            if self.thread:
                self.thread.join()
            self.latest = None
            self.state = 'disconnected'
            self.fps = 0

    def stream(self):
        if self.sample:
            while not self.stop.wait(.04):
                yield self.sample
            return
        from .camera import opened, identity, chunks
        with opened() as d:
            self.info = identity(d)
            if self.info != dict(name="P1", firmware="00.00.00.04"):
                raise ValueError("Unreviewed profile")
            last = time.monotonic()
            def stopped():
                if time.monotonic() - last > 10:
                    raise TimeoutError("No valid frames")
                return self.stop.is_set()
            with closing(chunks(d, stopped)) as data:
                for b in frames(data):
                    last = time.monotonic()
                    yield b

    def run(self):
        delay = .5
        while not self.stop.is_set():
            self.state = 'connecting'
            start = None
            try:
                with closing(self.stream()) as stream:
                    for frame in stream:
                        now = time.monotonic()
                        self.sequence += 1
                        if start is None:
                            start, base = now, self.sequence
                        elif now-start >= 1:
                            self.fps = round((self.sequence-base)/(now-start),2)
                            start, base = now, self.sequence
                        self.latest = (self.sequence,time.monotonic_ns(),time.time_ns()//1000,frame)
                        self.state = 'streaming'
                        delay = .5
            except (OSError, ValueError, KeyError) as exc:
                self.errors += 1
                self.error = str(exc)
                self.fps = 0
                self.latest = None
                if isinstance(exc,(KeyError,ValueError)) or getattr(exc,'errno',0) in (13,16):
                    self.state = 'fault'
                    return
                self.state = 'recovering'
                self.stop.wait(delay)
                delay = min(delay*2,8)
