# Using the photo booth from a Mac

## Option A: open the app hosted on the Pi (the current setup)

The Pi captures the photo; the Mac only needs a browser, so Mac camera
permission is not involved.

1. Connect the Mac and Pi to the same local network.
2. Start the app on the Pi as described in [KIOSK.md](KIOSK.md).
3. Open **<http://tsa.local:8080>**.

Avahi on the Pi provides the `tsa.local` hostname, and the app advertises the
Bonjour service **Liberty City Photo Booth** (`_http._tcp`, port 8080). To see
it from Terminal on the Mac:

```bash
dns-sd -B _http._tcp local.
dns-sd -L "Liberty City Photo Booth" _http._tcp local.
```

If the name does not resolve, use the Pi's current LAN address temporarily:

```bash
ip -brief address       # run on the Pi; look for the wlan0 IPv4 address
```

For the current installation that address is `192.168.178.53`, giving
<http://192.168.178.53:8080>. It can change after DHCP renewal or reboot.

### Troubleshooting Pi access

- **Service does not appear:** confirm the app is running, Avahi is active on
  the Pi (`systemctl is-active avahi-daemon`), and UDP 5353 is allowed.
- **Service appears but the page does not open:** confirm port 8080 is listening
  on `0.0.0.0`, then try the numeric address. Check the Pi firewall and that
  both devices are on the same LAN rather than guest/client isolation.
- **Camera error or placeholder:** on the Pi check the startup log and
  `GET /api/state`. The tracked configuration should report `OV5647Camera`;
  Mac camera privacy settings do not affect this backend.
- **Stale video:** the backend retains only the newest raw frame. At 1080p the
  current Pi processes about 13 fps; lowering capture resolution or preview
  quality can reduce CPU load, but any new mode needs a fresh camera test.
- **Dim or warm camera color:** the balanced configuration uses gamma `1.95`,
  contrast `1.05`, saturation `1.35`, and BGR gains `[1.08, 1.02, 0.98]` to
  lift midtones and reduce the yellow indoor cast. The former gamma `2.2`
  brightened the image but washed out saturation. Adjust these in `config.yaml`
  and restart the app; test with a person in the intended lighting rather than
  judging only a blank wall.

## Option B: run the app and camera locally on the Mac

This is a separate development setup. In `config.yaml`, set:

```yaml
host: 127.0.0.1
mdns:
  enabled: false
camera:
  backend: opencv
  index: 0
```

Then install the OpenCV dependency group and grant camera permission to the
terminal app under **System Settings → Privacy & Security → Camera**:

```bash
uv sync --group opencv
uv run python run.py
```

Open <http://127.0.0.1:8080>. If several cameras are attached, change
`camera.index`. Close Zoom, FaceTime, Photo Booth, and other camera users if
OpenCV reports that camera 0 cannot be opened, and fully restart the terminal
after changing privacy permissions.
