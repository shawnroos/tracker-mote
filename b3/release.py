"""Build a deterministic, plugin-only Tracker CE preview archive."""
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo
from device import Device
from patch_codec import encode_patch
from presets import BANK, ENGINE, PATCHES, make_patch


def build(image, target):
    device = Device(image)
    if device.header.type_id_play_tracker != 714 or device.header.patch_folder != 'B3K':
        raise ValueError('wrong engine')
    payload = {ENGINE: image.read_bytes()}
    for name, sound in BANK.items():
        payload[PATCHES + name + '.patch'] = encode_patch(make_patch(device, sound))
    with ZipFile(target, 'w') as z:
        for name, data in payload.items():
            z.writestr(ZipInfo(name), data)
    print(f'{target}: B3K + {len(BANK)} patches')


if __name__ == '__main__':
    image, target = map(Path,sys.argv[1:])
    build(image, target)
