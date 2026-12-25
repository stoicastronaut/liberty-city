import logging
from pathlib import Path

from photobooth.app import create_app
from photobooth.config import load_config


def main():
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    config = load_config(Path(__file__).parent / "config.yaml")
    config["storage_dir"] = str(
        (Path(__file__).parent / config["storage_dir"]).resolve()
    )
    app = create_app(config)
    try:
        app.run(host=config["host"], port=config["port"], threaded=True)
    finally:
        app.extensions["booth_camera"].close()


if __name__ == "__main__":
    main()
