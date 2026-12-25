# Photo Booth Plan (agreed spec)

## Locked decisions

- **UI:** web kiosk — Flask backend, Chromium kiosk frontend on the Pi
- **Hardware:** Raspberry Pi 5 + Pi Camera Module via Picamera2 (libcamera);
  a real camera may be swapped in later behind the same abstraction
- **Dev/Mac camera:** OpenCV backend (`uv sync --group opencv`) for webcams on
  macOS/Linux; `auto` selects picamera2 → opencv → fake
- **GTA mode v1:** character picked **at random** at capture time
- **Extensibility:** modes are plugins; new mode = new folder + one line in
  `config.yaml`, no core changes

## Shared booth flow (state machine)

`ATTRACT → MODE_SELECT → INTRO → COUNTDOWN → CAPTURING → RESULT → ATTRACT`

- Idle timeout (~30 s) returns to ATTRACT from any state
- Result screen auto-resets after ~20 s
- Backend owns the state; frontend polls `GET /api/state`

## Mode contract

Each mode implements:

```python
class Mode:
    id: str                 # "gta"
    name: str               # "Which GTA character are you?"
    def instructions(self) -> dict: ...                   # intro screen content
    def on_capture(self, photo_path: str) -> dict: ...    # process photo, return result
    def result_view(self, result: dict) -> dict: ...      # result screen content
```

The core handles idle timeout, countdown, camera, and storage. The frontend
renders screens generically from mode-returned data, with mode-specific
theming via CSS/assets.

## GTA mode v1 flow

1. Attract screen → tap to start
2. Mode select → GTA card
3. Intro → instructions + "Smile like you mean it!"
4. Live preview + 3-2-1 countdown → full-resolution JPEG capture
5. Result → random character, themed overlay frame, name + short quote,
   photo + metadata (timestamp, mode, character) saved to disk
6. Reset to attract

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
├── hardware/camera.py   # Picamera2 + fake camera behind one interface
├── modes/          # base.py contract, registry, gta.py
└── ui/             # templates + static assets (kiosk frontend)
tests/
scripts/            # kiosk autostart / systemd examples
```
