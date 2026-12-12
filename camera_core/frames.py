import hashlib
import struct

SIZE = 77464


def valid(b):
    return (len(b) == SIZE and b[0] == b[-12] == 12 and
            b[1] in (140,141) and b[-11] in (142,143) and b[2:6] == b[-10:-6])


def frames(chunks):
    buf = bytearray()
    for chunk in chunks:
        buf.extend(chunk)
        while len(buf) >= SIZE:
            pos = buf.find(12)
            if pos < 0:
                buf.clear()
                break
            del buf[:pos]
            if len(buf) < SIZE:
                break
            if buf[1] in (140,141) and valid(memoryview(buf)[:SIZE]):
                yield bytes(buf[:SIZE])
                del buf[:SIZE]
            else:
                del buf[:1]


def planes(b):
    if not valid(b):
        raise ValueError("Invalid P1 frame")
    view = memoryview(b)
    return view[12:38412], view[38412:39052], view[39052:-12]


def celsius(raw):
    return raw / 64 - 273.15


def stats(b):
    raw = struct.unpack("<19200H", planes(b)[2])
    lo, hi = min(raw), max(raw)
    def xy(v):
        y,x = divmod(raw.index(v),160)
        return [x,y]
    return dict(sha256=hashlib.sha256(b).hexdigest(), width=160, height=120,
                counter=int.from_bytes(b[2:6],"little"), markers=[b[:12].hex(),b[-12:].hex()],
                center_raw=raw[9680], center=celsius(raw[9680]), minimum=celsius(lo),
                maximum=celsius(hi), mean=celsius(sum(raw)/len(raw)), cold=xy(lo), hot=xy(hi))
