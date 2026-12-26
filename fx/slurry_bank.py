"""SLURRY v1. Indices are part of the saved preset format; append, don't reorder."""
from bank import Control, menu

MODELS = ("Classic", "Super", "Analog", "Sync", "Hyper", "Ensemble", "Shimmer",
          "Dimension", "Swarm", "Cloud", "Scatter", "Noise", "Haze")
SHAPES = ("Native", "Linear", "Exp", "Inverse", "Super", "Random", "Pairs", "Cluster")
STACKS = ("Off", "Oct Up", "Oct Down", "Octaves", "Fifth", "Fourth", "Power", "Major",
          "Minor", "Sus2", "Sus4", "Major7", "Minor7", "Fifths", "Sub", "Deep Sub")

PARAMS = (
    menu("Model", 1, *MODELS), Control("Voices", 2, 16, 7, ""), Control("Amount", 0, 100, 40),
    Control("Mix", 0, 100, 80), menu("Shape", 0, *SHAPES), Control("Blend", 0, 100, 62),
    Control("Width", 0, 200, 100), menu("Stack", 0, *STACKS), Control("Drift", 0, 100, 25),
    Control("Spread", 0, 100, 40), Control("Tone", 0, 100, 75), Control("Seed", 0, 9999, 0, ""),
)


def sound(model, voices, amount, mix, shape, blend, width, stack, drift, spread, tone, seed):
    return (MODELS.index(model), voices, amount, mix, SHAPES.index(shape), blend, width,
            STACKS.index(stack), drift, spread, tone, seed)


PRESETS = {
    "Close Double": sound("Classic", 3, 18, 72, "Linear", 55, 68, "Off", 12, 19, 84, 5),
    "String Section": sound("Classic", 12, 56, 88, "Pairs", 74, 121, "Off", 33, 62, 56, 127),
    "Wide Saw": sound("Super", 7, 58, 100, "Native", 76, 110, "Off", 6, 38, 94, 0),
    "Split Atom": sound("Super", 7, 95, 100, "Native", 81, 115, "Off", 0, 40, 100, 0),
    "Power Grid": sound("Super", 16, 68, 90, "Exp", 86, 125, "Power", 15, 26, 86, 6),
    "Tape Choir": sound("Analog", 5, 38, 82, "Cluster", 67, 88, "Off", 59, 33, 52, 312),
    "Loose Motor": sound("Analog", 8, 84, 100, "Random", 89, 77, "Oct Down", 96, 58, 37, 8),
    "Reset Teeth": sound("Sync", 5, 82, 95, "Inverse", 83, 93, "Off", 12, 8, 100, 19),
    "Chrome Fifth": sound("Sync", 9, 48, 88, "Pairs", 73, 87, "Fifth", 30, 16, 71, 34),
    "Short Circuit": sound("Hyper", 6, 39, 77, "Linear", 60, 132, "Off", 18, 27, 96, 68),
    "Liquid Metal": sound("Hyper", 11, 95, 100, "Inverse", 87, 154, "Off", 94, 70, 77, 1),
    "Tine Chorus": sound("Ensemble", 7, 48, 83, "Native", 68, 104, "Off", 50, 50, 84, 0),
    "Sea Legs": sound("Ensemble", 7, 95, 100, "Native", 94, 110, "Off", 50, 50, 98, 0),
    "Halo": sound("Shimmer", 7, 58, 100, "Native", 69, 108, "Off", 50, 50, 50, 0),
    "Glass Sky": sound("Shimmer", 7, 95, 100, "Native", 86, 100, "Off", 50, 50, 50, 0),
    "High Windows": sound("Shimmer", 12, 81, 95, "Exp", 84, 135, "Sus2", 36, 61, 75, 71),
    "Side Room": sound("Dimension", 5, 44, 75, "Pairs", 64, 155, "Off", 21, 54, 81, 38),
    "Wall To Wall": sound("Dimension", 9, 91, 92, "Inverse", 76, 183, "Off", 39, 88, 64, 9),
    "Vocal Dust": sound("Swarm", 7, 50, 81, "Native", 66, 96, "Off", 39, 46, 78, 8),
    "Inside Out": sound("Swarm", 7, 95, 100, "Native", 94, 119, "Off", 50, 50, 95, 0),
    "Low Mist": sound("Cloud", 7, 58, 100, "Native", 70, 92, "Off", 50, 50, 50, 0),
    "Suspended": sound("Cloud", 7, 95, 100, "Native", 86, 100, "Off", 50, 50, 50, 0),
    "Night Swell": sound("Cloud", 14, 89, 94, "Cluster", 91, 119, "Minor7", 22, 78, 35, 9),
    "Ghost Steps": sound("Scatter", 5, 49, 76, "Linear", 66, 94, "Off", 20, 73, 66, 17),
    "Paper Cuts": sound("Scatter", 11, 99, 100, "Random", 96, 146, "Fifths", 75, 96, 91, 405),
    "Sandpaper": sound("Noise", 5, 41, 66, "Random", 57, 88, "Off", 45, 42, 97, 91),
    "White Out": sound("Noise", 13, 96, 100, "Random", 100, 161, "Off", 100, 63, 100, 322),
    "Soft Focus": sound("Haze", 7, 58, 100, "Native", 71, 100, "Off", 50, 50, 50, 0),
    "Shoegaze": sound("Haze", 7, 95, 100, "Native", 87, 100, "Off", 50, 50, 50, 0),
    "Faded Major": sound("Haze", 12, 88, 94, "Pairs", 84, 126, "Major7", 62, 81, 43, 39),
}
