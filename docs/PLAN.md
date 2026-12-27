# Photo Booth Plan (agreed spec)

## Locked decisions

- **UI:** web kiosk — Flask backend, Chromium kiosk frontend on the Pi
- **Hardware:** Raspberry Pi 5 + OV5647 on CAM1 through the raw V4L2
  `rp1-cfe` backend; fixed 1920×1080 capture with verified GBRG demosaic,
  horizontal flip, and gamma correction
- **Other cameras:** Picamera2 remains available on supported Pi systems;
  OpenCV (`uv sync --group opencv`) supports macOS/Linux webcams. `auto`
  selects picamera2 → opencv → fake, so this Pi selects `ov5647` explicitly
- **LAN access:** Flask binds to `0.0.0.0:8080`; Avahi provides `tsa.local`
  and the app advertises a `_http._tcp` Bonjour service for the Mac
- **GTA mode v1:** character picked **at random** at capture time
- **Extensibility:** modes are plugins; new mode = new folder + one line in
  `config.yaml`, no core changes

## Shared booth flow (state machine)

`ATTRACT → MODE_SELECT → INTRO → (COUNTDOWN → CAPTURING) × capture_count → RESULT → ATTRACT`

- Idle timeout (~30 s) returns to ATTRACT from any state
- Result screen auto-resets after ~20 s
- Backend owns the state; frontend polls `GET /api/state`

## Mode contract

Each mode implements:

```python
class Mode:
    id: str                 # "gta"
    name: str               # "Which GTA character are you?"
    capture_count: int = 1  # classic uses 3
    def instructions(self) -> dict: ...                   # intro screen content
    def on_capture(self, photo_path: str, context: dict | None = None) -> dict: ...
    def result_view(self, result: dict) -> dict: ...      # final screen content
```

Frame-capable modes also expose `frames` and `default_frame_id`. The selected
frame ID is passed to `on_capture` as `context["frame_id"]`.

For a multi-capture mode, `result_view` receives `{"captures": [...]}` after
the last shot. The core repeats the full countdown after each capture finishes,
and handles idle timeout, camera, and storage. Photos are stored under
`data/photos/<mode-id>/`. A final result handler builds multi-photo composites
under `data/<mode-id>/collage/`. The frontend renders single photos and
multi-photo collages generically from mode-returned data.

## GTA mode v1 flow

1. Attract screen → tap to start
2. Mode select → GTA card
3. Intro → instructions + "Smile like you mean it!"
4. Live preview + 3-2-1 countdown → full-resolution JPEG capture
5. Result → random character, themed overlay frame, name + short quote,
   photo + metadata (timestamp, mode, character) saved to disk
6. Reset to attract

## Classic Photo Booth flow

1. Select **Classic Photo Booth** and review the three-shot instructions.
2. Take photo 1 after a three-second countdown, then photo 2 after a fresh
   three-second countdown, then photo 3 after another full countdown.
3. Show all three JPEGs in a vertical result collage. Each capture starts its
   next countdown only after the previous file has been saved.
4. Save the photos in `data/photos/photoboot-classic/`, save the composite in
   `data/photos/photoboot-classic/collage/`, and reset to attract.

## Frames flow

1. Select **Frames** and choose one of six designs on the stream-free intro screen.
2. Start the countdown with the selected transparent PNG over the live preview.
3. Capture one JPEG and atomically composite the same overlay into the saved file.
4. Show the framed photo and frame name, save its metadata in
   `data/photos/frames/`, and reset to attract.

## Later versions (not v1)

- Quiz-based character assignment, green-screen backgrounds
- Printing, QR code to download photos
- More modes (registered in config, same contract)

## Project layout

```
config.yaml         # enabled modes, countdown, idle timeout, camera backend
run.py              # entry point
photobooth/
├── app.py          # Flask app factory + routes
├── state_machine.py
├── storage.py
├── hardware/camera.py   # backend factory and shared camera interface
├── hardware/ov5647.py   # RAW10 capture + latest-frame worker
├── network.py      # Bonjour/mDNS HTTP advertisement
├── modes/          # base.py contract, registry, gta.py
└── ui/             # templates + static assets (kiosk frontend)
tests/
scripts/            # kiosk autostart / systemd examples
```
