"""Bounded offline RGBA to MP4 export."""
import asyncio
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from fastapi import HTTPException, Request
from fastapi.responses import Response

FRAME = 160 * 120 * 4
LIMIT = 8_000_000


def encode(folder, portrait):
    output = folder/'clip.mp4'
    size = '120x160' if portrait else '160x120'
    subprocess.run([
        imageio_ffmpeg.get_ffmpeg_exe(), '-nostdin', '-loglevel', 'error',
        '-f', 'rawvideo', '-pixel_format', 'rgba', '-video_size', size,
        '-framerate', '25', '-i', str(folder/'input'), '-an',
        '-vf', 'scale=iw*4:ih*4:flags=neighbor', '-c:v', 'libx264',
        '-threads', '2', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
        '-crf', '18', '-maxrate', '1800k', '-bufsize', '1800k',
        '-movflags', '+faststart', str(output)
    ], check=True, timeout=45)
    if output.stat().st_size > LIMIT:
        raise HTTPException(413, 'MP4 exceeds 8 MB')
    return output.read_bytes()


def register(app):
    busy = asyncio.Lock()

    @app.post('/api/v1/video')
    async def video(request: Request, portrait: bool = False):
        if busy.locked():
            raise HTTPException(409, 'Encoder busy')
        async with busy:
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                total = 0
                try:
                    async with asyncio.timeout(20):
                        with (folder/'input').open('wb') as out:
                            async for part in request.stream():
                                total += len(part)
                                if total > 750 * FRAME:
                                    raise HTTPException(413, 'Maximum clip is 30 seconds')
                                out.write(part)
                    if not total or total % FRAME:
                        raise HTTPException(400, 'Expected complete RGBA frames')
                    data = await asyncio.to_thread(encode, folder, portrait)
                except (TimeoutError, OSError, subprocess.SubprocessError) as exc:
                    raise HTTPException(503, 'Video export failed') from exc
                return Response(data, media_type='video/mp4',
                                headers={'Cache-Control':'no-store'})
