import time
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, Response, jsonify, render_template, send_from_directory, url_for

from .config import with_defaults
from .hardware.camera import create_camera
from .modes import load_modes
from .state_machine import BoothStateMachine
from .storage import Storage


def create_app(config: dict | None = None, camera=None, storage=None) -> Flask:
    cfg = with_defaults(config)
    app = Flask(__name__, template_folder="ui/templates", static_folder="ui/static")

    camera = camera or create_camera(cfg["camera"])
    camera.start()
    storage = storage or Storage(cfg["storage_dir"])
    modes = load_modes(cfg["modes"])

    def handle_capture(mode, context=None):
        photo_path = storage.new_photo_path(mode.id)
        photo_reference = photo_path.relative_to(storage.photos_dir).as_posix()
        camera.capture(photo_path)
        if context is None:
            result = mode.on_capture(str(photo_path))
        else:
            result = mode.on_capture(str(photo_path), context)
        result["photo_url"] = url_for("photo_file", filename=photo_reference)
        storage.save_metadata(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "mode": mode.id,
                "photo": photo_reference,
                "result": result,
            }
        )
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
        countdown_seconds=cfg["countdown_seconds"],
        idle_timeout_seconds=cfg["idle_timeout_seconds"],
        result_timeout_seconds=cfg["result_timeout_seconds"],
    )

    app.extensions["booth"] = booth
    app.extensions["booth_camera"] = camera
    app.extensions["booth_storage"] = storage

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/state")
    def api_state():
        state = booth.poll()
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

    @app.post("/api/modes/<mode_id>/begin")
    def api_begin(mode_id):
        if mode_id not in modes:
            return jsonify({"error": f"unknown mode: {mode_id}"}), 404
        if not booth.begin_countdown():
            return jsonify({"error": "invalid transition"}), 409
        return jsonify(booth.snapshot())

    @app.post("/api/reset")
    def api_reset():
        booth.reset()
        return jsonify(booth.snapshot())

    @app.get("/api/photos/<path:filename>")
    def photo_file(filename):
        return send_from_directory(storage.photos_dir, filename)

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
                    frame = camera.preview_frame()
                    yield (
                        b"--frame\r\nContent-Type: image/jpeg\r\n\r\n"
                        + frame
                        + b"\r\n"
                    )
                    time.sleep(0.05)
            except (GeneratorExit, BrokenPipeError, ConnectionResetError):
                return
            except Exception as exc:
                app.logger.warning("Video stream ended: %s", exc)
                return

        return Response(
            generate(), mimetype="multipart/x-mixed-replace; boundary=frame"
        )

    return app
