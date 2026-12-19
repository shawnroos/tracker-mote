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

ORIGINALS = {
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

# Rows follow the three pages in CONTROLS. The first six in each group are
# starting points for a mix; the last six treat the sample as new material.
ADDITIONS = {
    "Granular": {
        # Size Density Pitch Mix | Scatter Detune Reverse Width | Shape Tail Seed Vary
        "Double Linen": (86, 35, 0, 32, 3, 18, 0, 86, 72, 0, 0, 32),
        "Bass Bloom": (240, 14, -12, 46, 5, 2, 0, 14, 88, 1, 0, 25),
        "Fifth Veil": (165, 24, 7, 51, 12, 4, 0, 70, 92, 1, 0, 34),
        "Soft Focus": (320, 14, 0, 68, 18, 9, 3, 56, 100, 2, 29, 18),
        "Brushwork": (42, 55, 0, 46, 11, 6, 18, 48, 28, 0, 0, 42),
        "High Strings": (220, 18, 12, 43, 9, 11, 0, 74, 92, 2, 0, 27),
        "Fireflies": (27, 19, 12, 77, 76, 32, 41, 98, 40, 2, 86, 28),
        "Tape Confetti": (85, 26, -3, 79, 75, 55, 38, 88, 17, 1, 764, 45),
        "Slow Avalanche": (390, 10, -12, 83, 65, 14, 77, 72, 84, 2, 0, 45),
        "Glass Rain": (116, 14, 5, 86, 85, 7, 95, 92, 65, 2, 0, 38),
        "Moth Wings": (18, 61, -7, 74, 13, 76, 52, 80, 48, 0, 0, 52),
        "Choir Melt": (300, 19, 3, 90, 41, 38, 28, 87, 91, 2, 204, 50),
    },
    "Slicer": {
        # BPM Grid Pattern Mix | Rolls Gate Pitch Reverse | Chance Fade Seed Vary
        "Pocket Fill": (120, 2, 0, 86, 2, 78, 0, 0, 58, 2, 0, 28),
        "Triplet Skip": (120, 1, 0, 100, 1, 66, 0, 0, 100, 4, 0, 30),
        "Hat Doubles": (120, 4, 1, 67, 2, 54, 0, 0, 62, 1, 0, 33),
        "Low Answer": (120, 0, 0, 90, 1, 91, -12, 0, 100, 6, 0, 24),
        "Ghost Notes": (90, 2, 3, 39, 1, 74, 0, 6, 72, 4, 33, 20),
        "Cut Time": (120, 0, 1, 96, 1, 48, 0, 0, 100, 8, 0, 35),
        "Mirror Steps": (120, 2, 0, 100, 1, 100, 0, 100, 100, 3, 0, 40),
        "Clock Gremlins": (120, 3, 3, 96, 3, 67, 7, 40, 86, 2, 143, 48),
        "Six Pack": (120, 0, 1, 94, 6, 72, 0, 0, 83, 2, 0, 42),
        "Reel Jam": (90, 0, 2, 100, 3, 93, -7, 62, 100, 9, 51, 32),
        "Pinball": (140, 1, 3, 92, 2, 55, 12, 20, 92, 1, 318, 39),
        "Paper Shredder": (120, 4, 2, 100, 5, 61, -5, 75, 88, 1, 0, 55),
    },
    "Delay": {
        # Time Regen Tone Mix | Bounce Pitch Drift Drive | Width Tail Seed Vary
        "Sidecar": (28, 6, 87, 32, 94, 0, 5, 0, 114, 0, 0, 22),
        "Clean Eighth": (250, 36, 95, 37, 0, 0, 0, 0, 100, 2, 0, 25),
        "Quarter Dub": (500, 73, 26, 51, 39, 0, 9, 16, 91, 6, 0, 33),
        "Cross Court": (375, 65, 80, 48, 100, 0, 0, 0, 117, 5, 0, 28),
        "Triplet Wire": (167, 55, 68, 44, 72, 0, 2, 4, 124, 3, 0, 30),
        "Cassette Choir": (45, 34, 62, 44, 32, 0, 57, 12, 128, 1, 38, 25),
        "Fifth Lantern": (333, 69, 84, 53, 82, 7, 1, 0, 110, 5, 0, 35),
        "Sinkhole": (520, 75, 49, 62, 62, -12, 8, 9, 110, 6, 0, 44),
        "Tin Spring": (32, 84, 72, 66, 76, 5, 16, 16, 118, 2, 0, 42),
        "Bad Splice": (205, 69, 34, 64, 45, -2, 75, 51, 108, 4, 79, 48),
        "Last Train": (1000, 70, 55, 56, 93, 0, 40, 6, 128, 9, 121, 24),
        "Helix": (128, 86, 69, 59, 89, 3, 12, 5, 119, 4, 619, 36),
    },
    "Space": {
        # Decay Tone Diffuse Mix | PreDly Shimmer Width LowCut | Freeze Tail Seed Vary
        "Drum Booth": (9, 38, 31, 31, 0, 0, 48, 240, 0, 1, 0, 30),
        "Vocal Plate": (62, 73, 93, 33, 38, 0, 99, 215, 0, 3, 0, 25),
        "Wooden Hall": (78, 39, 80, 47, 24, 0, 88, 68, 0, 5, 0, 29),
        "Air Return": (52, 96, 68, 42, 6, 18, 124, 590, 0, 3, 0, 34),
        "Back Wall": (45, 60, 19, 41, 144, 0, 64, 120, 0, 3, 0, 34),
        "Velvet Stage": (81, 53, 86, 43, 54, 14, 105, 156, 0, 5, 64, 21),
        "Chapel Bells": (88, 86, 60, 58, 96, 56, 108, 315, 0, 7, 0, 36),
        "Buried Choir": (98, 23, 97, 82, 14, 38, 87, 25, 0, 10, 44, 33),
        "Orbiting Ice": (92, 72, 82, 78, 112, 96, 112, 330, 1, 8, 0, 38),
        "Night Ferry": (97, 35, 64, 72, 0, 0, 72, 45, 1, 7, 0, 35),
        "Signal Flare": (73, 88, 27, 69, 185, 84, 132, 410, 0, 5, 223, 32),
        "Still Life": (89, 60, 92, 100, 21, 28, 92, 140, 1, 9, 333, 22),
    },
}

PRESETS = {name: {**ORIGINALS[name], **ADDITIONS[name]} for name in CONTROLS}
