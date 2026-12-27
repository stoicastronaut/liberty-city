import argparse
import logging
import signal
from pathlib import Path

from photobooth.app import create_app
from photobooth.config import load_config
from photobooth.network import MdnsAnnouncer


def _handle_sigterm(_signum, _frame):
    raise KeyboardInterrupt


def main(argv=None):
    parser = argparse.ArgumentParser(description="Run the Liberty City photo booth.")
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Log booth diagnostics, including GTA face detection, model scores and draws.",
    )
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    log = logging.getLogger("photobooth")
    log.setLevel(logging.DEBUG if args.debug else logging.INFO)
    log.debug("Booth debug logging enabled")
    config = load_config(Path(__file__).parent / "config.yaml")
    config["storage_dir"] = str(
        (Path(__file__).parent / config["storage_dir"]).resolve()
    )
    app = create_app(config)
    announcer = MdnsAnnouncer(
        config.get("mdns"), host=config["host"], port=config["port"]
    )
    previous_sigterm = signal.signal(signal.SIGTERM, _handle_sigterm)
    try:
        announcer.start()
        app.run(host=config["host"], port=config["port"], threaded=True)
    except KeyboardInterrupt:
        pass
    finally:
        announcer.close()
        app.extensions["booth_camera"].close()
        signal.signal(signal.SIGTERM, previous_sigterm)


if __name__ == "__main__":
    main()
