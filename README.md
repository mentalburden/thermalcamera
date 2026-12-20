# ThermalCamera Project

View live thermal images from a ThermalMaster P1 on Android or Linux. Vibe coded by @mntlbrdn.

## Android

[Download P1 Thermal 0.2.0 for Android](https://github.com/mentalburden/thermalcamera/raw/refs/heads/main/android/mntlbrdn-thermal-cam.apk)

This is a **debug build** for Android 8.0 (API 26) or later. Your device needs USB host support. The [android folder](android/) contains the APK only. The source code in this repository is for the Linux viewer.

1. Open the downloaded APK on your phone and follow the installation prompts.
2. Connect the P1, open **P1 Thermal**, and grant USB access when prompted.
3. Check the minimum (↓), center (+), and maximum (↑) temperatures above the image. If the image stays blank, open the menu and check **Diagnostics** for USB connection and streaming messages.

| Live view | Artichoke in a pot | Diagnostics and app version |
| :---: | :---: | :---: |
| ![Thermal view with center crosshair](screenshots/thermal-cam-apk-test1.png) | ![Thermal image of an artichoke in a hot pot](screenshots/thermal-cam-apk-test2-artichoke.png) | ![P1 USB startup log and About panel](screenshots/thermal-cam-apk-menu.png) |

APK SHA-256

```text
612f035e8facc7d57ff5e4b4cbe9ec0f871856c50fdc070cdc04016711426914
```

## Linux

The Linux viewer runs in your browser using a local Python server. Adjust palettes, save photos and MP4 clips, or capture raw frames for temperature analysis.

![ThermalMaster P1 viewer, screenshot 1](screenshots/screenshot1.png)

![ThermalMaster P1 viewer, screenshot 2](screenshots/screenshot2.png)

### Run

Use Python 3.12 and libusb. On Ubuntu, install `python3-venv` and `libusb-1.0-0`. Connect the P1 and run the launcher from the project directory.

```sh
./start.sh
```

Open http://127.0.0.1:8000. Press Ctrl+C to stop. The first launch needs internet access to install dependencies. Subsequent launches work offline.

### Controls

Use the menu for rotation, temperature units, palettes, and raw capture. Use **Capture** to save the original USB frame and its JSON metadata in `captures/` for later temperature analysis.

Use `./start.sh --replay captures/FILE.bin` to view a saved frame or `./start.sh --synthetic` to preview the interface without a camera.

### Photos and video

Click the camera button at the bottom right to download a PNG. The browser saves the thermal canvas at its native resolution with the current palette, temperature range, and rotation. Photos and videos exclude the controls, temperature labels, and markers. Use raw capture to preserve the sensor values.

Click the red button to start recording and click it again to stop. The browser buffers up to 30 seconds of rendered frames at 25 FPS and locks rotation during recording. Recording also stops if the stream goes stale. The local server uses FFmpeg to encode the frames as an H.264 MP4, then the viewer displays a download link. Clips are limited to 8 MB.

### USB protocol

The Python driver uses PyUSB and libusb to communicate with the P1 (`3474:45c2`). On interface 0, it sends an 18-byte command with vendor request `0x20`. The command type is big-endian. The remaining numeric fields are little-endian, including the CRC-16/XMODEM checksum over the first 16 bytes. The driver reads an acknowledgement (`0x22`), the response (`0x21`), then a final acknowledgement (`0x22`).

On firmware `00.00.00.04`, streaming starts in two stages. The driver sends the start command, waits one second, selects alternate setting 1 on interface 1, and sends device request `0xEE`. After two seconds it attempts a short read from bulk IN endpoint `0x81`, then sends the start command again.

USB reads can split a frame across transfers. The driver assembles 77,464-byte frames and checks that the 12-byte start and end markers carry matching counters. Between them are a 38,400-byte brightness plane, 640 bytes of metadata, and a 38,400-byte temperature plane. Each of the 160 × 120 temperature samples is an unsigned little-endian 16-bit value. At default gain, the viewer converts each sample using `°C = raw / 64 − 273.15`.
