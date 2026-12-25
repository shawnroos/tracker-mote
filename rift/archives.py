"""Write a bank's ZIPs only after every variant has passed a read-back check."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


def write_archives(directory, archives):
    # Stage beside the outputs so each replacement is a same-filesystem rename.
    with TemporaryDirectory(dir=directory) as temp:
        for name, files in archives.items():
            path = Path(temp, name)
            with ZipFile(path, 'w', ZIP_DEFLATED) as archive:
                for member, data in files.items():
                    archive.writestr(member, data)
            with ZipFile(path) as archive:
                if archive.namelist() != list(files) or any(archive.read(k) != v for k, v in files.items()):
                    raise ValueError(f'{name}: archive contents differ from the input bank')
        for name in archives:
            path = Path(temp, name).replace(directory / name)
            print(name, sha256(path.read_bytes()).hexdigest())
