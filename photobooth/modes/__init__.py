from .base import Mode
from .busted import BustedMode
from .frames import FramesMode
from .gif_booth import GifBoothMode
from .gta import GTAMode
from .photoboot_classic import PhotobootClassicMode
from .predictions import PredictionsMode

BUILTIN_MODES = {
    GTAMode.id: GTAMode,
    PhotobootClassicMode.id: PhotobootClassicMode,
    FramesMode.id: FramesMode,
    BustedMode.id: BustedMode,
    GifBoothMode.id: GifBoothMode,
    PredictionsMode.id: PredictionsMode,
}


def load_modes(mode_ids, storage_root=None, storage=None) -> dict:
    if storage is not None:
        storage_root = storage.root
    modes = {}
    for mode_id in mode_ids:
        if mode_id not in BUILTIN_MODES:
            raise ValueError(
                f"Unknown mode '{mode_id}'. Built-in modes: {sorted(BUILTIN_MODES)}"
            )
        if mode_id == BustedMode.id:
            mode = BustedMode(storage_root=storage_root)
        else:
            mode = BUILTIN_MODES[mode_id]()
        if storage is not None:
            bind_storage = getattr(mode, "bind_storage", None)
            if bind_storage is not None:
                bind_storage(storage)
        modes[mode_id] = mode
    return modes
