import logging
import time
from contextlib import contextmanager, ExitStack

import usb.core
import usb.util

from .protocol import transact


def devices():
    return list(usb.core.find(find_all=True, idVendor=0x3474, idProduct=0x45c2))


@contextmanager
def opened():
    found = devices()
    if len(found) > 1:
        raise ValueError("Multiple P1 cameras connected")
    if len(found) != 1:
        raise IOError(f"Expected one P1, found {len(found)}")
    dev = found[0]
    with ExitStack() as stack:
        stack.callback(usb.util.dispose_resources, dev)
        config = dev.get_active_configuration()
        if config.bConfigurationValue != 1 or not any(
                ep.bEndpointAddress == 129 and ep.bmAttributes == 2 for ep in config[1,1]):
            raise IOError("Unexpected USB layout")
        for i in (0, 1):
            usb.util.claim_interface(dev, i)
            stack.callback(usb.util.release_interface, dev, i)
        yield dev


def identity(dev):
    return {k: transact(dev,k).partition(bytes(1))[0].decode("ascii", "replace")
            for k in ("name", "firmware")}


def chunks(dev, stopped=None):
    transact(dev, "start")
    time.sleep(1)
    dev.set_interface_altsetting(1,1)
    try:
        if dev.ctrl_transfer(0x40, 0xee, 0, 1, None, 1000):
            raise IOError("Unexpected enable response")
        time.sleep(2)
        try:
            logging.info("prime bytes=%d", len(dev.read(129,77440,100)))
        except usb.core.USBTimeoutError:
            logging.info("prime timeout")
        transact(dev, "start")
        deadline = time.monotonic() + 5
        while (not stopped() if stopped else time.monotonic() < deadline):
            try:
                yield dev.read(129,16384,250)
            except usb.core.USBTimeoutError:
                continue
        if stopped is not None:
            return
        raise TimeoutError("No valid frame in five seconds")
    finally:
        dev.set_interface_altsetting(1,0)
