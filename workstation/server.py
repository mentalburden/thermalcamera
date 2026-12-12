import argparse
import asyncio
import json
import struct
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

from camera_core.worker import Worker
from camera_core.frames import stats
from workstation.video import register

ROOT = Path(__file__).resolve().parents[1]
HOSTS = {'localhost:8000','127.0.0.1:8000'}


def packet(item, source):
    seq, mono, utc, b = item
    flags = {'usb':3, 'synthetic':7, 'replay':11}[source]
    return struct.pack('<4sBBHIHHQQQII', b'TMP1',1,1,48,flags,160,120,
                       seq,mono,utc,int.from_bytes(b[2:6],'little'),38400) + b[39052:-12]


def create(w):
    @asynccontextmanager
    async def lifespan(app):
        w.connect()
        try:
            yield
        finally:
            await asyncio.to_thread(w.disconnect)

    app = FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
    clients = set()
    register(app)

    @app.middleware("http")
    async def guard(req, call):
        h = req.headers
        host = h.get("host")
        origin = h.get("origin")
        if host not in HOSTS or origin and origin != 'http://'+host:
            return Response(status_code=403)
        if req.method == 'POST' and (not origin or h.get('x-p1') != '1'
                                     or h.get("content-type") != ("application/octet-stream" if req.url.path == "/api/v1/video" else "application/json")):
            return Response(status_code=403)
        return await call(req)

    @app.get('/api/v1/state')
    @app.get('/api/v1/device')
    @app.get('/api/v1/diagnostics')
    async def state():
        return dict(state=w.state,source=w.source,device=w.info,sequence=w.sequence,
                    fps=w.fps,errors=w.errors,error=w.error,clients=len(clients),shutter=False)

    @app.post('/api/v1/connect')
    def connect():
        w.connect()

    @app.post('/api/v1/disconnect')
    def disconnect():
        w.disconnect()

    @app.post('/api/v1/shutter')
    def shutter():
        raise HTTPException(409,'Calibration not validated')

    @app.post('/api/v1/capture')
    def capture():
        item = w.latest
        if not item or time.monotonic_ns()-item[1] > 500000000:
            raise HTTPException(409,'No fresh frame')
        folder = ROOT/'captures'
        folder.mkdir(exist_ok=True)
        key = uuid.uuid4().hex
        b = item[-1]
        (folder/(key+'.bin')).write_bytes(b)
        (folder/(key+'.json')).write_text(json.dumps(dict(source=w.source,utc_us=item[2],
                                                         **w.info,**stats(b))))
        return {'id':key}

    @app.get('/api/v1/captures/{key}')
    def download(key:uuid.UUID):
        path = ROOT/'captures'/(key.hex+'.bin')
        if path.is_symlink() or not path.is_file():
            raise HTTPException(404)
        return Response(path.read_bytes(),media_type='application/octet-stream')

    @app.websocket('/ws/v1/thermal')
    async def thermal(ws:WebSocket):
        host = ws.headers.get('host')
        if host not in HOSTS or ws.headers.get('origin') != 'http://'+host or len(clients)>=4:
            await ws.close()
            return
        clients.add(ws)
        try:
            await ws.accept()
            last = 0
            incoming = asyncio.create_task(ws.receive())
            try:
                while not incoming.done():
                    item = w.latest
                    if item and item[0] != last:
                        await asyncio.wait_for(ws.send_bytes(packet(item,w.source)),1)
                        last = item[0]
                    await asyncio.sleep(.01)
            finally:
                incoming.cancel()
        except (WebSocketDisconnect, TimeoutError, OSError):
            pass
        finally:
            clients.discard(ws)

    app.mount('/', StaticFiles(directory=ROOT/'frontend',html=True))
    return app


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    source = p.add_mutually_exclusive_group()
    source.add_argument('--synthetic',action='store_true')
    source.add_argument('--replay')
    a = p.parse_args()
    worker = Worker('replay' if a.replay else 'synthetic' if a.synthetic else 'usb',a.replay)
    uvicorn.run(create(worker),host='127.0.0.1',port=8000,ws_per_message_deflate=False,
                ws_max_size=1024,ws_max_queue=1)
