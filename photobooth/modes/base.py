class Mode:
    id = ""
    name = ""

    def instructions(self) -> dict:
        raise NotImplementedError

    def on_capture(self, photo_path: str) -> dict:
        raise NotImplementedError

    def result_view(self, result: dict) -> dict:
        raise NotImplementedError
