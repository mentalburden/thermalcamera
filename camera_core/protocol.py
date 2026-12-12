import json
import struct
import logging
from binascii import crc_hqx
from pathlib import Path

COMMANDS = json.loads((Path(__file__).resolve().parents[1] / "protocol/commands.json").read_text())
ALLOWED = {"name": (257,129,1,30), "firmware": (257,129,2,12),
           "status": (0x1021,129,0,2), "start": (303,129,0,1)}


def encode(c):
    body = struct.pack(">H", c["type"]) + struct.pack(
        "<HH6xH2x", c["param"], c["register"], c["response"])
    packet = body + struct.pack("<H", crc_hqx(body, 0))
    if packet.hex() != c["hex"]:
        raise ValueError("command fixture mismatch")
    return packet


def transact(dev, key):
    spec = COMMANDS[key]
    if tuple(spec[k] for k in ("type","param","register","response")) != ALLOWED.get(key):
        raise PermissionError(key)
    if dev.ctrl_transfer(0x41, 0x20, 0, 0, encode(spec), 1000) != 18:
        raise IOError("short command")

    def read(request, size):
        data = bytes(dev.ctrl_transfer(0xc1, request, 0, 0, size, 1000))
        logging.info("%s request=%x length=%d response=%s", key, request, len(data), data.hex())
        if len(data) != size:
            raise IOError("short response")
        return data

    for expected in (2, 3):
        ack = read(0x22, 1)[0]
        if ack != expected:
            raise IOError(f"{key}: expected {expected}, received {ack}")
        if expected == 2:
            result = read(0x21, spec["response"])
    return result
