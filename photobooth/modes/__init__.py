from .base import Mode
from .frames import FramesMode
from .gta import GTAMode
from .photoboot_classic import PhotobootClassicMode

BUILTIN_MODES = {
    GTAMode.id: GTAMode,
    PhotobootClassicMode.id: PhotobootClassicMode,
    FramesMode.id: FramesMode,
}


def load_modes(mode_ids) -> dict:
    modes = {}
    for mode_id in mode_ids:
        if mode_id not in BUILTIN_MODES:
            raise ValueError(
                f"Unknown mode '{mode_id}'. Built-in modes: {sorted(BUILTIN_MODES)}"
            )
        modes[mode_id] = BUILTIN_MODES[mode_id]()
    return modes
