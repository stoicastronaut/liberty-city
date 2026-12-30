import pytest

from photobooth.hardware.camera import create_camera
from photobooth.hardware.ov5647 import (
    RAW_MBUS_FORMAT,
    RAW_PIXEL_FORMAT,
    OV5647Camera,
    RawConfig,
    apply_bgr_gains,
    apply_saturation,
    build_capture_command,
    build_color_lut,
    configure_pipeline,
    discover_media_device,
    resolve_media_device,
    unpack_raw10,
)


def test_explicit_ov5647_backend_uses_working_pi_defaults():
    camera = create_camera({"backend": "ov5647"})

    assert isinstance(camera, OV5647Camera)
    assert camera.config.capture_size == (1920, 1080)
    assert camera.config.framerate == 30
    assert camera.config.hflip is True
    assert camera.config.gamma == 1.95
    assert camera.config.contrast == 1.05
    assert camera.config.saturation == 1.35
    assert camera.config.bgr_gains == (1.08, 1.02, 0.98)
    assert camera.config.media_device == "/dev/media0"
    assert camera.config.video_device == "/dev/video0"
    assert camera.config.sensor_entity == "ov5647 11-0036"
    assert camera.config.sensor_device == "/dev/v4l-subdev2"


def test_media_discovery_requires_rp1_cfe_and_the_configured_sensor(monkeypatch):
    topologies = {
        "/dev/media0": "driver pispbe\n",
        "/dev/media1": "driver rp1-cfe\n",
        "/dev/media2": 'driver rp1-cfe\n"ov5647 11-0036":0\n',
    }
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked",
        lambda command: topologies[command[2]],
    )

    assert (
        discover_media_device(
            "/tools/media-ctl",
            "ov5647 11-0036",
            devices=["/dev/media0", "/dev/media1", "/dev/media2"],
        )
        == "/dev/media2"
    )


def test_media_discovery_skips_devices_that_cannot_be_queried(monkeypatch):
    def fake_run(command):
        if command[2] == "/dev/media0":
            raise RuntimeError("device unavailable")
        return 'driver rp1-cfe\n"ov5647 11-0036":0\n'

    monkeypatch.setattr("photobooth.hardware.ov5647.run_checked", fake_run)

    assert (
        discover_media_device(
            "/tools/media-ctl",
            "ov5647 11-0036",
            devices=["/dev/media0", "/dev/media1"],
        )
        == "/dev/media1"
    )


def test_media_discovery_reports_when_no_matching_device_exists(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked",
        lambda command: "driver pispbe\n",
    )

    with pytest.raises(RuntimeError, match="Could not find"):
        discover_media_device(
            "/tools/media-ctl",
            "ov5647 11-0036",
            devices=["/dev/media0"],
        )


def test_auto_media_device_uses_the_discovered_device(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.discover_media_device",
        lambda media_ctl, sensor_entity: "/dev/media2",
    )
    config = RawConfig(media_device="auto")

    resolved = resolve_media_device(config, "/tools/media-ctl")

    assert resolved.media_device == "/dev/media2"
    assert config.media_device == "auto"


def test_explicit_media_device_is_preserved(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.discover_media_device",
        lambda *args: pytest.fail("explicit devices must not be discovered"),
    )
    config = RawConfig(media_device="/dev/media7")

    assert resolve_media_device(config, "/tools/media-ctl") is config


def test_ov5647_requires_start(tmp_path):
    camera = OV5647Camera({})

    with pytest.raises(RuntimeError, match="not started"):
        camera.preview_frame()
    with pytest.raises(RuntimeError, match="not started"):
        camera.capture(tmp_path / "photo.jpg")
    camera.close()
    camera.close()


def test_ov5647_rejects_invalid_raw_width():
    with pytest.raises(ValueError, match="divisible by four"):
        OV5647Camera({"capture_size": [1921, 1080]})


@pytest.mark.parametrize(
    ("config", "message"),
    [
        ({"contrast": 0}, "contrast"),
        ({"saturation": -0.1}, "saturation"),
        ({"bgr_gains": [1, 1]}, "bgr_gains"),
        ({"bgr_gains": [1, -0.1, 1]}, "bgr_gains"),
    ],
)
def test_ov5647_rejects_invalid_color_settings(config, message):
    with pytest.raises(ValueError, match=message):
        OV5647Camera(config)


def test_raw10_conversion_keeps_four_high_bytes_and_skips_padding():
    np = pytest.importorskip("numpy")
    frame = bytes(
        [
            1,
            2,
            3,
            4,
            90,
            88,
            88,
            88,
            5,
            6,
            7,
            8,
            91,
            89,
            89,
            89,
        ]
    )

    result = unpack_raw10(frame, width=4, height=2, row_bytes=8)

    assert isinstance(result, np.ndarray)
    assert result.tolist() == [[1, 2, 3, 4], [5, 6, 7, 8]]


def test_color_lut_supports_neutral_gamma_and_contrast():
    np = pytest.importorskip("numpy")

    lut = build_color_lut(gamma=1.0, contrast=1.0)

    assert np.array_equal(lut, np.arange(256, dtype=np.uint8))
    brighter = build_color_lut(gamma=2.0, contrast=1.0)
    assert brighter[64] > 64
    contrasted = build_color_lut(gamma=1.0, contrast=2.0)
    assert contrasted[64] < 64
    assert contrasted[128] == 128
    assert contrasted[0] == 0
    assert contrasted[255] == 255


def test_bgr_gains_rebalance_channels_and_clip_highlights():
    np = pytest.importorskip("numpy")
    pixels = np.array([[[100, 120, 140], [250, 250, 250]]], dtype=np.uint8)

    result = apply_bgr_gains(pixels, (1.1, 1.0, 0.9))

    np.testing.assert_array_equal(result[0, 0], [110, 120, 126])
    np.testing.assert_array_equal(result[0, 1], [255, 250, 225])
    assert np.array_equal(apply_bgr_gains(pixels, (1.0, 1.0, 1.0)), pixels)


def test_decode_preserves_verified_demosaic_before_tone(monkeypatch):
    camera = OV5647Camera(
        {"capture_size": [4, 4], "hflip": False, "gamma": 1.0, "contrast": 1.0}
    )
    calls = []

    class CV2Stub:
        COLOR_BayerGBRG2BGR = 317

        def cvtColor(self, frame, code):
            calls.append(("demosaic", code))
            return "color"

    camera._cv2 = CV2Stub()
    camera._row_bytes = 0
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.unpack_raw10", lambda *args: object()
    )
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.apply_bgr_gains",
        lambda color, gains: calls.append(("gains", gains)) or "balanced",
    )
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.apply_saturation",
        lambda color, saturation, cv2: calls.append(("saturation", saturation))
        or "done",
    )

    assert camera._decode_frame(b"raw") == "done"
    assert calls == [
        ("demosaic", CV2Stub.COLOR_BayerGBRG2BGR),
        ("gains", (1.08, 1.02, 0.98)),
        ("saturation", 1.35),
    ]


def test_saturation_boosts_chroma_and_preserves_gray():
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    pixels = np.array([[[100, 100, 200], [80, 80, 80]]], dtype=np.uint8)

    result = apply_saturation(pixels, 1.25, cv2)

    assert result[0, 0, 0] < pixels[0, 0, 0]
    assert result[0, 0, 2] > pixels[0, 0, 2]
    assert np.array_equal(result[0, 1], pixels[0, 1])
    assert np.array_equal(apply_saturation(pixels, 1.0, cv2), pixels)


def test_pipeline_preserves_owner_configuration(monkeypatch):
    commands = []
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked",
        lambda command: commands.append(command) or "",
    )
    config = RawConfig()

    configure_pipeline(config, "/tools/media-ctl", "/tools/v4l2-ctl")

    assert commands[0] == ["/tools/media-ctl", "-d", "/dev/media0", "-r"]
    assert commands[1][-1] == (
        '"csi2":4 -> "rp1-cfe-csi2_ch0":0 [1], "csi2":4 -> "pisp-fe":0 [0]'
    )
    formats = commands[2][-1]
    assert f"{RAW_MBUS_FORMAT}/1920x1080" in formats
    assert '"ov5647 11-0036":0' in formats
    assert '"csi2":4' in formats
    assert commands[3][-1] == (
        "--set-ctrl=auto_exposure=0,gain_automatic=1,white_balance_automatic=1"
    )


def test_capture_command_uses_packed_raw_pixel_format():
    command = build_capture_command(RawConfig(), "/tools/v4l2-ctl")

    assert command == [
        "/tools/v4l2-ctl",
        "-d",
        "/dev/video0",
        f"--set-fmt-video=width=1920,height=1080,pixelformat={RAW_PIXEL_FORMAT}",
        "--stream-mmap",
        "--stream-to=-",
    ]
