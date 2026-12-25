import time
from datetime import datetime, timezone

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

    def handle_capture(mode):
        photo_path = storage.new_photo_path(mode.id)
        camera.capture(photo_path)
        result = mode.on_capture(str(photo_path))
        view = mode.result_view(result)
        storage.save_metadata(
            {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "mode": mode.id,
                "photo": photo_path.name,
                "result": result,
            }
        )
        view["photo_url"] = url_for("photo_file", filename=photo_path.name)
        return view

    booth = BoothStateMachine(
        modes,
        capture_handler=handle_capture,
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
