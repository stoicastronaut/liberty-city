import time
from datetime import datetime, timezone
from pathlib import Path

from flask import (
    Flask,
    Response,
    abort,
    jsonify,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from .config import with_defaults
from .hardware.camera import create_camera
from .modes import load_modes
from .modes.gif_booth import GifBoothMode, GifRecording
from .modes.gta_card import save_match_card
from .sharing import ShareService
from .state_machine import BoothStateMachine
from .storage import Storage


def create_app(config: dict | None = None, camera=None, storage=None) -> Flask:
    cfg = with_defaults(config)
    app = Flask(__name__, template_folder="ui/templates", static_folder="ui/static")

    camera = camera or create_camera(cfg["camera"])
    camera.start()
    storage = storage or Storage(cfg["storage_dir"])
    modes = load_modes(
        cfg["modes"], storage_root=storage.root, storage=storage
    )
    share_cfg = cfg["share"]
    share_service = (
        ShareService(
            storage,
            base_url=share_cfg.get("base_url"),
            port=cfg["port"],
        )
        if share_cfg.get("enabled", False)
        else None
    )

    def handle_capture(mode, context=None):
        photo_path = storage.new_photo_path(mode.id)
        photo_reference = photo_path.relative_to(storage.photos_dir).as_posix()
        camera.capture(photo_path)
        if context is None:
            result = mode.on_capture(str(photo_path))
        else:
            result = mode.on_capture(str(photo_path), context)
        result["photo_url"] = url_for("photo_file", filename=photo_reference)
        metadata = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mode": mode.id,
            "photo": photo_reference,
            "result": result,
        }
        if mode.id == "gta":
            try:
                match_path = save_match_card(
                    photo_path, result["character"], storage, app.static_folder
                )
            except Exception:
                # The original capture remains usable if optional artwork fails.
                app.logger.exception("Could not create GTA match card")
            else:
                match_reference = match_path.relative_to(storage.root).as_posix()
                result["match"] = match_reference
                result["match_url"] = url_for(
                    "gta_match_file", filename=match_path.name
                )
                metadata.update(
                    {
                        "record_type": "gta_match",
                        "match": match_reference,
                        "match_url": result["match_url"],
                    }
                )
        if mode.id == "busted" and result.get("record_path"):
            # Only expose files produced in Busted's exact record directory;
            # never turn an arbitrary path returned by a mode into a URL.
            record_path = Path(result["record_path"]).expanduser().resolve()
            records_dir = storage.mode_dir("busted", "records").resolve()
            if record_path.parent != records_dir:
                raise ValueError("Busted record is outside its storage directory")
            record_reference = record_path.relative_to(storage.root).as_posix()
            result["record"] = record_reference
            result["record_url"] = url_for(
                "busted_record_file", filename=record_path.name
            )
            metadata.update(
                {
                    "record_type": "busted_record",
                    "record": record_reference,
                    "record_url": result["record_url"],
                }
            )
        storage.save_metadata(metadata)
        return result

    def handle_result(mode, captures):
        if int(getattr(mode, "capture_count", 1)) <= 1:
            return {}

        collage_path = storage.save_collage(
            mode.id, [capture["photo_path"] for capture in captures]
        )
        collage_reference = collage_path.relative_to(storage.root).as_posix()
        collage_url = url_for(
            "collage_file", mode_id=mode.id, filename=collage_path.name
        )
        photo_references = [
            Path(capture["photo_path"]).relative_to(storage.photos_dir).as_posix()
            for capture in captures
        ]
        storage.save_metadata(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "mode": mode.id,
                "record_type": "collage",
                "collage": collage_reference,
                "photos": photo_references,
                "result": {"collage_url": collage_url},
            }
        )
        return {"collage_url": collage_url}

    booth = BoothStateMachine(
        modes,
        capture_handler=handle_capture,
        result_handler=handle_result,
        recording_handler=lambda style, stamp: GifRecording(camera, storage, style, stamp),
        countdown_seconds=cfg["countdown_seconds"],
        idle_timeout_seconds=cfg["idle_timeout_seconds"],
        result_timeout_seconds=cfg["result_timeout_seconds"],
    )

    app.extensions["booth"] = booth
    app.extensions["booth_camera"] = camera
    app.extensions["booth_storage"] = storage
    app.extensions["booth_shares"] = share_service

    @app.before_request
    def restrict_remote_clients():
        if share_service is None or not share_cfg.get("remote_share_only", True):
            return None
        if request.remote_addr in {"127.0.0.1", "::1"}:
            return None
        if request.path.startswith("/share/"):
            return None
        return Response("Forbidden\n", status=403, mimetype="text/plain")

    def share_or_404(token):
        share = share_service.get(token) if share_service is not None else None
        if share is None:
            abort(404)
        return share

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/share/<token>")
    def share_page(token):
        return render_template("share.html", share=share_or_404(token))

    @app.get("/share/<token>/media")
    def share_media(token):
        share = share_or_404(token)
        response = send_from_directory(
            share.media_path.parent,
            share.media_path.name,
            mimetype=share.content_type,
        )
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    @app.get("/share/<token>/download")
    def share_download(token):
        share = share_or_404(token)
        response = send_from_directory(
            share.media_path.parent,
            share.media_path.name,
            mimetype=share.content_type,
            as_attachment=True,
            download_name=share.media_path.name,
        )
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    @app.get("/share/<token>/qr.png")
    def share_qr(token):
        share = share_or_404(token)
        try:
            payload = share_service.qr_png(share)
        except ImportError:
            app.logger.error("QR support requires the qrcode package")
            return Response(
                "QR support is not installed\n",
                status=503,
                mimetype="text/plain",
            )
        response = Response(payload, mimetype="image/png")
        response.headers["Cache-Control"] = "private, max-age=3600"
        return response

    @app.get("/api/state")
    def api_state():
        state = booth.poll()
        if (
            share_service is not None
            and state.get("state") == "result"
            and state.get("result")
        ):
            try:
                share = share_service.share_for_result(
                    state["mode"]["id"], state["result"]
                )
                if share is not None:
                    state["share"] = {
                        "url": share_service.public_url(share.token),
                        "qr_url": url_for("share_qr", token=share.token),
                    }
            except (OSError, RuntimeError, ValueError) as exc:
                app.logger.warning("Could not create photo share: %s", exc)
        state["camera_backend"] = type(camera).__name__
        return jsonify(state)

    @app.post("/api/start")
    def api_start():
        if not booth.start():
            return jsonify({"error": "invalid transition"}), 409
        return jsonify(booth.snapshot())

    @app.post("/api/modes/<mode_id>/select")
    def api_select_mode(mode_id):
        if mode_id not in modes:
            return jsonify({"error": f"unknown mode: {mode_id}"}), 404
        if not booth.select_mode(mode_id):
            return jsonify({"error": "invalid transition"}), 409
        return jsonify(booth.snapshot())

    @app.post("/api/modes/<mode_id>/frames/<frame_id>/select")
    def api_select_frame(mode_id, frame_id):
        if mode_id not in modes or not getattr(modes[mode_id], "frames", None):
            return jsonify({"error": "mode does not support frames"}), 404
        try:
            selected = booth.select_frame(frame_id)
        except KeyError:
            return jsonify({"error": f"unknown frame: {frame_id}"}), 404
        if not selected:
            return jsonify({"error": "invalid transition"}), 409
        return jsonify(booth.snapshot())

    @app.post("/api/modes/frames/background/<setting>")
    def api_frame_background(setting):
        if setting not in ("on", "off"):
            return jsonify({"error": "invalid background setting"}), 400
        if not booth.set_background(setting == "on"):
            return jsonify({"error": "background unavailable"}), 409
        return jsonify(booth.snapshot())

    @app.post("/api/modes/<mode_id>/begin")
    def api_begin(mode_id):
        if mode_id not in modes:
            return jsonify({"error": f"unknown mode: {mode_id}"}), 404
        try:
            started = booth.begin_countdown(
                mode_id, request.form.get("style"), request.form.get("stamp") == "on"
            )
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        if not started:
            return jsonify({"error": "invalid transition"}), 409
        return jsonify(booth.snapshot())

    @app.post("/api/modes/gif-booth/again")
    def api_record_again():
        if not booth.record_again():
            return jsonify({"error": "invalid transition"}), 409
        return jsonify(booth.snapshot())

    @app.get("/api/gif-booth/<folder>/<filename>")
    def recording_file(folder, filename):
        suffix = {"gifs": ".gif", "thumbnails": ".jpg"}.get(folder)
        if not suffix or not filename.endswith(suffix):
            return jsonify({"error": "unknown recording"}), 404
        return send_from_directory(
            storage.mode_dir(GifBoothMode.id, folder), filename
        )

    @app.post("/api/reset")
    def api_reset():
        booth.reset()
        return jsonify(booth.snapshot())

    @app.get("/api/photos/<path:filename>")
    def photo_file(filename):
        return send_from_directory(storage.photos_dir, filename)

    @app.get("/api/gta/matches/<path:filename>")
    def gta_match_file(filename):
        matches_dir = storage.mode_dir("gta", "matches").resolve()
        requested = (matches_dir / filename).resolve()
        if (
            requested.parent != matches_dir
            or requested.suffix.lower() not in {".jpg", ".jpeg"}
            or not requested.is_file()
        ):
            return jsonify({"error": "match card not found"}), 404
        return send_from_directory(
            matches_dir, requested.name, mimetype="image/jpeg"
        )

    prediction_mode = modes.get("predictions")
    if prediction_mode is not None:

        @app.get("/api/predictions/cards/<path:filename>")
        def prediction_card_file(filename):
            cards_dir = prediction_mode.cards_dir.resolve()
            requested = (cards_dir / filename).resolve()
            if requested.parent != cards_dir or requested.suffix.lower() != ".jpg":
                return jsonify({"error": "card not found"}), 404
            return send_from_directory(cards_dir, requested.name)

    @app.get("/api/busted/records/<path:filename>")
    def busted_record_file(filename):
        # Serve only one JPEG filename from Busted's exact record directory.
        normalized = filename.replace("\\", "/")
        if (
            not filename
            or filename.startswith(".")
            or normalized != filename
            or Path(normalized).name != normalized
            or normalized in {".", ".."}
            or Path(normalized).suffix.lower() not in {".jpg", ".jpeg"}
        ):
            return jsonify({"error": "invalid record filename"}), 404
        try:
            records_dir = storage.mode_dir("busted", "records").resolve()
            candidate = (records_dir / filename).resolve()
        except (OSError, ValueError):
            return jsonify({"error": "invalid record filename"}), 404
        if candidate.parent != records_dir or not candidate.is_file():
            return jsonify({"error": "record not found"}), 404
        return send_from_directory(
            records_dir,
            filename,
            mimetype="image/jpeg",
        )

    @app.get("/api/collage/<mode_id>/<path:filename>")
    def collage_file(mode_id, filename):
        try:
            collage_dir = storage.collage_dir(mode_id)
        except ValueError:
            return jsonify({"error": "invalid mode"}), 404
        return send_from_directory(collage_dir, filename)

    @app.get("/video_feed")
    def video_feed():
        def generate():
            try:
                while True:
                    started = time.monotonic()
                    scene = booth.preview_background()
                    frame = camera.preview_frame()
                    if scene:
                        frame = modes["frames"].background.preview(frame, scene)
                    yield (
                        b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                        + frame
                        + b"\r\n"
                    )
                    elapsed = time.monotonic() - started
                    time.sleep(max(0, 0.1 - elapsed) if scene else 0.05)
            except (GeneratorExit, BrokenPipeError, ConnectionResetError):
                return
            except Exception as exc:
                app.logger.warning("Video stream ended: %s", exc)
                return

        return Response(
            generate(), mimetype="multipart/x-mixed-replace; boundary=frame"
        )

    return app
