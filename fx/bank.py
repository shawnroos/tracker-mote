"""PTFX controls in editor order, and factory .ptp values (one tuple per sound)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Control:
    label: str
    low: int
    high: int
    default: int
    unit: str = "%"
    choices: tuple = ()


def menu(label, default, *choices):
    return Control(label, 0, len(choices) - 1, default, "", choices)


SEEDS = (Control("Seed", 0, 9999, 0, ""), Control("Vary", 0, 100, 55))
TAIL = Control("Tail", 0, 16, 3, "s")
PITCH = Control("Pitch", -12, 12, 0, "st")
CONTROLS = {
    "Granular": (
        Control("Size", 8, 400, 110, "ms"), Control("Density", 2, 64, 24, "Hz"), PITCH, Control("Mix", 0, 100, 65),
        Control("Scatter", 0, 100, 22), Control("Detune", 0, 100, 8, "ct"),
        Control("Reverse", 0, 100, 10), Control("Width", 0, 100, 70),
        Control("Shape", 0, 100, 65), Control("Tail", 0, 2, 1, "s"), *SEEDS),
    "Slicer": (
        Control("BPM", 60, 240, 120, ""), menu("Grid", 2, "1/8", "1/8T", "1/16", "1/16T", "1/32"),
        menu("Pattern", 1, "Repeat", "Stutter", "Rewind", "Shuffle"), Control("Mix", 0, 100, 100),
        Control("Rolls", 1, 8, 2, "x"), Control("Gate", 10, 100, 86), PITCH,
        Control("Reverse", 0, 100, 0), Control("Chance", 0, 100, 85), Control("Fade", 1, 20, 3, "ms"), *SEEDS),
    "Delay": (
        Control("Time", 20, 1700, 375, "ms"), Control("Regen", 0, 94, 47),
        Control("Tone", 0, 100, 54), Control("Mix", 0, 100, 38),
        Control("Bounce", 0, 100, 85), PITCH, Control("Drift", 0, 100, 10), Control("Drive", 0, 100, 12),
        Control("Width", 0, 150, 100), TAIL, *SEEDS),
    "Space": (
        Control("Decay", 0, 100, 76), Control("Tone", 0, 100, 55),
        Control("Diffuse", 0, 100, 65), Control("Mix", 0, 100, 38),
        Control("PreDly", 0, 200, 15, "ms"), Control("Shimmer", 0, 100, 32),
        Control("Width", 0, 150, 100), Control("LowCut", 0, 800, 90, "Hz"),
        menu("Freeze", 0, "Off", "End"), TAIL, *SEEDS),
}

PRESETS = {
    "Granular": {
        "Silk": (145, 30, 0, 44, 8, 6, 0, 62, 88, 1, 0, 55),
        "Glass Dust": (55, 46, 12, 72, 44, 19, 28, 96, 62, 1, 0, 55),
        "Reverse Fog": (280, 20, -5, 88, 40, 7, 100, 88, 97, 2, 0, 55),
        "Broken Radio": (39, 21, 7, 72, 64, 38, 22, 64, 12, 1, 417, 65),
    },
    "Slicer": {
        "Double Take": (120, 0, 0, 100, 1, 96, 0, 0, 100, 3, 0, 55),
        "Ratchet": (120, 2, 1, 100, 4, 76, 0, 0, 100, 2, 0, 55),
        "Backspin": (120, 0, 2, 90, 1, 94, -5, 100, 100, 5, 0, 55),
        "Loose Bolts": (120, 1, 3, 95, 2, 88, 0, 25, 77, 4, 91, 46),
    },
    "Delay": {
        "Tape Head": (375, 56, 35, 42, 21, 0, 28, 35, 93, 4, 0, 55),
        "Slap": (94, 11, 72, 32, 8, 0, 0, 9, 100, 1, 0, 55),
        "Octave Relay": (250, 57, 78, 45, 95, 12, 4, 7, 114, 5, 0, 55),
        "Sunken Fifths": (480, 64, 44, 55, 78, -7, 22, 21, 107, 7, 42, 24),
    },
    "Space": {
        "Small Room": (26, 61, 45, 26, 8, 0, 80, 155, 0, 2, 0, 55),
        "Ice Cathedral": (96, 75, 88, 59, 46, 89, 120, 190, 0, 9, 0, 55),
        "Permafrost": (95, 64, 70, 76, 0, 60, 120, 60, 1, 12, 0, 55),
        "Ghost Track": (90, 49, 84, 100, 12, 61, 110, 85, 0, 8, 283, 58),
    },
}
