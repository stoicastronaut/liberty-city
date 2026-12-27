import pytest

from photobooth.hardware.ov5647 import RawConfig, read_frame_layout


FORMAT_OUTPUT = """Format Video Capture:
\tWidth/Height      : 1920/1080
\tPixel Format      : 'pGAA' (10-bit packed Bayer)
\tField             : None
\tBytes per Line    : 2400
\tSize Image        : 2592000
\tColorspace        : Raw
"""


def test_read_frame_layout_returns_negotiated_stride_and_size(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked", lambda command: FORMAT_OUTPUT
    )

    assert read_frame_layout(RawConfig(), "/tools/v4l2-ctl") == (2400, 2592000)


def test_read_frame_layout_rejects_unexpected_dimensions(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked",
        lambda command: FORMAT_OUTPUT.replace("1920/1080", "1280/720"),
    )

    with pytest.raises(RuntimeError, match="unexpected format"):
        read_frame_layout(RawConfig(), "/tools/v4l2-ctl")


def test_read_frame_layout_rejects_unexpected_pixel_format(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked",
        lambda command: FORMAT_OUTPUT.replace("'pGAA'", "'RG10'"),
    )

    with pytest.raises(RuntimeError, match="unexpected format"):
        read_frame_layout(RawConfig(), "/tools/v4l2-ctl")


def test_read_frame_layout_rejects_unparseable_output(monkeypatch):
    monkeypatch.setattr(
        "photobooth.hardware.ov5647.run_checked", lambda command: "not a format"
    )

    with pytest.raises(RuntimeError, match="Could not parse"):
        read_frame_layout(RawConfig(), "/tools/v4l2-ctl")
