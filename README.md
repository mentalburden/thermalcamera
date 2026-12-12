# ThermalMaster P1

A local thermal camera viewer for Linux. View live temperatures, adjust palettes, and save photos, MP4 clips, or raw frames. Vibe coded by @mntlbrdn

## Run

Use Python 3.12 and libusb. On Ubuntu, install `python3-venv` and `libusb-1.0-0`. Connect the P1 and run:

```sh
./start.sh
```

Open http://127.0.0.1:8000. Press Ctrl+C to stop. The first launch needs internet access to install dependencies. Subsequent launches work offline.

## Controls

Use the menu for rotation, temperature units, palettes, and raw capture. The camera and record buttons save PNG photos and MP4 clips up to 30 seconds. Raw frames and metadata are saved in `captures/`.

Use `./start.sh --replay captures/FILE.bin` to view a saved frame or `./start.sh --synthetic` to preview the interface without a camera.
