class Mode:
    id = ""
    name = ""
    capture_count = 1

    def instructions(self) -> dict:
        raise NotImplementedError

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        raise NotImplementedError

    def result_view(self, result: dict) -> dict:
        raise NotImplementedError
