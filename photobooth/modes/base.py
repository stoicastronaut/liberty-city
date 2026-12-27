class Mode:
    id = ""
    name = ""
    capture_count = 1
    show_instructions_during_countdown = False

    def start_session(self) -> None:
        """Optional hook called when a guest enters this mode."""

    def end_session(self) -> None:
        """Optional hook called when the booth resets for another guest."""

    def instructions(self) -> dict:
        raise NotImplementedError

    def on_capture(self, photo_path: str, context: dict | None = None) -> dict:
        raise NotImplementedError

    def result_view(self, result: dict) -> dict:
        raise NotImplementedError
