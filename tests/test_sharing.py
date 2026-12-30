import json
import time

import pytest

from photobooth.app import create_app
from photobooth.modes import gif_booth
from photobooth.sharing import ShareService
from photobooth.storage import Storage

BASE_URL = "http://192.168.178.101:8080"


def make_app(tmp_path, modes=None, share_overrides=None):
    share = {
        "enabled": True,
        "base_url": BASE_URL,
        "remote_share_only": True,
    }
    share.update(share_overrides or {})
    app = create_app(
        {
            "countdown_seconds": 0,
            "storage_dir": str(tmp_path / "data"),
            "camera": {"backend": "fake"},
            "modes": modes or ["gta"],
            "share": share,
        }
    )
    app.testing = True
    return app


def capture_gta(client):
    assert client.post("/api/start").status_code == 200
    assert client.post("/api/modes/gta/select").status_code == 200
    assert client.post("/api/modes/gta/begin").status_code == 200
    state = client.get("/api/state").get_json()
    assert state["state"] == "result"
    return state


def share_token(state):
    return state["share"]["url"].rsplit("/", 1)[-1]


def test_gta_share_page_media_download_and_persistent_idempotent_link(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()
    state = capture_gta(client)
    share = state["share"]
    token = share_token(state)

    assert len(token) == 32
    assert share["url"] == f"{BASE_URL}/share/{token}"
    assert share["qr_url"] == f"/share/{token}/qr.png"
    assert client.get("/api/state").get_json()["share"] == share

    storage = app.extensions["booth_storage"]
    record_path = storage.root / "shares" / f"{token}.json"
    record = json.loads(record_path.read_text())
    assert record["mode"] == "gta"
    assert record["media"].startswith("photos/gta/matches/")
    assert len(list((storage.root / "shares").glob("*.json"))) == 1

    page = client.get(f"/share/{token}")
    assert page.status_code == 200
    assert b"Your photo is ready" in page.data
    assert f"/share/{token}/media".encode() in page.data
    assert f"/share/{token}/download".encode() in page.data

    media = client.get(f"/share/{token}/media")
    assert media.status_code == 200
    assert media.mimetype == "image/jpeg"
    assert state["result"]["match_url"].startswith("/api/gta/matches/")
    assert media.data == client.get(state["result"]["match_url"]).data
    assert media.data != client.get(state["result"]["photo_url"]).data
    assert media.headers["Cache-Control"] == "private, max-age=3600"

    download = client.get(f"/share/{token}/download")
    assert download.status_code == 200
    assert download.data == media.data
    assert "attachment" in download.headers["Content-Disposition"]

    # A new service instance reloads the persistent record instead of duplicating it.
    reloaded = ShareService(storage, base_url=BASE_URL)
    assert reloaded.share_for_result("gta", state["result"]).token == token
    assert len(list((storage.root / "shares").glob("*.json"))) == 1


def test_qr_png_decodes_to_absolute_share_url(tmp_path):
    cv2 = pytest.importorskip("cv2")
    np = pytest.importorskip("numpy")
    app = make_app(tmp_path)
    client = app.test_client()
    state = capture_gta(client)
    token = share_token(state)

    response = client.get(f"/share/{token}/qr.png")

    assert response.status_code == 200
    assert response.mimetype == "image/png"
    assert response.data.startswith(b"\x89PNG\r\n\x1a\n")
    image = cv2.imdecode(
        np.frombuffer(response.data, dtype=np.uint8), cv2.IMREAD_COLOR
    )
    payload, points, _ = cv2.QRCodeDetector().detectAndDecode(image)
    assert points is not None
    assert payload == state["share"]["url"]


def test_gif_worker_result_receives_a_share(tmp_path, monkeypatch):
    monkeypatch.setattr(gif_booth, "FPS", 2)
    monkeypatch.setattr(gif_booth, "SECONDS", 1)
    app = make_app(tmp_path, modes=["gif-booth"])
    client = app.test_client()
    client.post("/api/start")
    client.post("/api/modes/gif-booth/select")
    assert client.post(
        "/api/modes/gif-booth/begin", data={"style": "classic"}
    ).status_code == 200

    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        state = client.get("/api/state").get_json()
        if state["state"] == "result":
            break
        time.sleep(0.02)
    else:
        pytest.fail("GIF did not finish")

    token = share_token(state)
    assert state["result"]["gif_url"].startswith("/api/gif-booth/gifs/")
    media = client.get(f"/share/{token}/media")
    assert media.status_code == 200
    assert media.mimetype == "image/gif"
    assert media.data == client.get(state["result"]["gif_url"]).data
    record = json.loads(
        (app.extensions["booth_storage"].root / "shares" / f"{token}.json").read_text()
    )
    assert record["mode"] == "gif-booth"
    assert record["media"].startswith("photos/gif-booth/gifs/")


def test_remote_clients_are_restricted_to_share_routes(tmp_path):
    app = make_app(tmp_path)
    local = app.test_client()
    state = capture_gta(local)
    token = share_token(state)
    remote = app.test_client()

    def remote_get(path):
        return remote.get(
            path, environ_overrides={"REMOTE_ADDR": "192.168.178.50"}
        )

    for path in ("/", "/api/state", state["result"]["photo_url"], "/static/share.js"):
        assert remote_get(path).status_code == 403

    for path in (
        f"/share/{token}",
        f"/share/{token}/media",
        f"/share/{token}/download",
        f"/share/{token}/qr.png",
    ):
        assert remote_get(path).status_code == 200

    assert local.get("/").status_code == 200
    assert local.get("/api/state").status_code == 200


def test_remote_share_only_can_be_disabled(tmp_path):
    app = make_app(tmp_path, share_overrides={"remote_share_only": False})
    client = app.test_client()
    response = client.get(
        "/", environ_overrides={"REMOTE_ADDR": "192.168.178.50"}
    )
    assert response.status_code == 200


def test_unknown_malformed_and_tampered_share_records_return_404(tmp_path):
    app = make_app(tmp_path)
    client = app.test_client()
    assert client.get("/share/not-a-token").status_code == 404
    assert client.get(f"/share/{'A' * 32}").status_code == 404
    assert client.get("/share/%2E%2E%2Fconfig.yaml").status_code == 404

    state = capture_gta(client)
    token = share_token(state)
    storage = app.extensions["booth_storage"]
    record_path = storage.root / "shares" / f"{token}.json"
    record = json.loads(record_path.read_text())
    record["media"] = "../config.yaml"
    record_path.write_text(json.dumps(record))
    (tmp_path / "config.yaml").write_text("secret")

    assert client.get(f"/share/{token}").status_code == 404
    assert client.get(f"/share/{token}/media").status_code == 404

    record_path.write_text("[]")
    assert client.get(f"/share/{token}").status_code == 404


@pytest.mark.parametrize(
    ("mode", "relative_path", "url_key", "url"),
    [
        ("gta", "photos/gta/guest.jpg", "photo_url", "/api/photos/gta/guest.jpg"),
        (
            "gta",
            "photos/gta/matches/match.jpg",
            "match_url",
            "/api/gta/matches/match.jpg",
        ),
        (
            "frames",
            "photos/frames/framed.jpg",
            "photo_url",
            "/api/photos/frames/framed.jpg",
        ),
        (
            "photoboot-classic",
            "photos/photoboot-classic/collage/collage.jpg",
            "collage_url",
            "/api/collage/photoboot-classic/collage.jpg",
        ),
        (
            "busted",
            "photos/busted/records/record.jpg",
            "record_url",
            "/api/busted/records/record.jpg",
        ),
        (
            "predictions",
            "photos/predictions/cards/card.jpg",
            "card_url",
            "/api/predictions/cards/card.jpg",
        ),
        (
            "gif-booth",
            "photos/gif-booth/gifs/loop.gif",
            "gif_url",
            "/api/gif-booth/gifs/loop.gif",
        ),
    ],
)
def test_every_mode_shares_its_final_media_exactly_once(
    tmp_path, mode, relative_path, url_key, url
):
    storage = Storage(tmp_path)
    media_path = tmp_path / relative_path
    media_path.parent.mkdir(parents=True, exist_ok=True)
    media_path.write_bytes(b"media")
    service = ShareService(storage, base_url=BASE_URL)

    first = service.share_for_result(mode, {url_key: url})
    second = service.share_for_result(mode, {url_key: url})

    assert first.token == second.token
    assert first.mode == mode
    assert first.media_path == media_path.resolve()
    assert first.media_reference == relative_path
    assert len(list((tmp_path / "shares").glob("*.json"))) == 1


def test_finished_card_is_preferred_over_original_photo(tmp_path):
    storage = Storage(tmp_path)
    original = tmp_path / "photos/predictions/original.jpg"
    card = tmp_path / "photos/predictions/cards/card.jpg"
    original.parent.mkdir(parents=True)
    card.parent.mkdir(parents=True)
    original.write_bytes(b"original")
    card.write_bytes(b"card")
    service = ShareService(storage, base_url=BASE_URL)

    share = service.share_for_result(
        "predictions",
        {
            "photo_url": "/api/photos/predictions/original.jpg",
            "card_url": "/api/predictions/cards/card.jpg",
        },
    )

    assert share.media_path == card.resolve()


def test_share_rejects_unsupported_and_traversing_media_urls(tmp_path):
    service = ShareService(Storage(tmp_path), base_url=BASE_URL)
    assert service.share_for_result("gta", {}) is None
    with pytest.raises(ValueError, match="Unsupported"):
        service.share_for_result("gta", {"photo_url": "/static/character.jpg"})
    with pytest.raises(ValueError, match="escapes"):
        service.share_for_result(
            "gta", {"photo_url": "/api/photos/..%2F..%2Fconfig.yaml"}
        )


def test_automatic_lan_url_and_explicit_base_url_validation(tmp_path, monkeypatch):
    monkeypatch.setattr("photobooth.sharing.primary_ipv4", lambda: "192.168.1.50")
    service = ShareService(Storage(tmp_path), port=8080)
    token = "A" * 32
    assert service.public_url(token) == f"http://192.168.1.50:8080/share/{token}"

    explicit = ShareService(Storage(tmp_path), base_url="http://tsa.local:8080/")
    assert explicit.public_url(token) == f"http://tsa.local:8080/share/{token}"

    for invalid in ("/relative", "ftp://tsa.local/share", "http://tsa.local/?x=1"):
        with pytest.raises(ValueError, match="base_url"):
            ShareService(Storage(tmp_path), base_url=invalid)


def test_sharing_is_opt_in_for_existing_app_configs(tmp_path):
    app = create_app(
        {
            "countdown_seconds": 0,
            "storage_dir": str(tmp_path / "data"),
            "camera": {"backend": "fake"},
            "modes": ["gta"],
        }
    )
    app.testing = True
    client = app.test_client()
    state = capture_gta(client)

    assert app.extensions["booth_shares"] is None
    assert "share" not in state
    assert not (tmp_path / "data" / "shares").exists()
