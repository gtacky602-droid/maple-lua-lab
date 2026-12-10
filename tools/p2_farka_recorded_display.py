"""Mount the verified R510 Farka scripts for one isolated Web battle server."""
from contextlib import contextmanager
import hashlib
from pathlib import Path
import subprocess
from unittest.mock import patch


ARTIFACT_SOURCE = '92529672e75ac2411b09b193096f9973e8045e01'
FILES = ('stygian-farka.lua', 'stygian-farka-moves.lua', 'stygian-farka-view.lua')


@contextmanager
def mount_farka_scripts(root, revision):
    root = root.resolve()
    assert revision in ('frozen', 'r510')
    contents = {}
    hashes = {}
    used = set()
    for name in FILES:
        if revision == 'r510':
            source = subprocess.check_output(['git', 'show', f'{ARTIFACT_SOURCE}:{name}'], cwd=root)
        else:
            source = (root/name).read_bytes()
        # Match Path.read_text's universal newlines on Windows.
        text = source.decode('utf8').replace('\r\n', '\n')
        contents[root/name] = text
        hashes[name] = hashlib.sha256(text.encode('utf8')).hexdigest()
    original = Path.read_text

    def loader(path, *args, **kwargs):
        if path in contents:
            used.add(path.name)
            return contents[path]
        return original(path, *args, **kwargs)

    with patch.object(Path, 'read_text', loader):
        yield {'version': revision, 'commit': ARTIFACT_SOURCE if revision == 'r510' else '37dd35fd0c45cc352426ae9fc2fd3c92d741308a',
               'luaSha256Normalized': hashes}, used
