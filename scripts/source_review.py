"""Conservative source compatibility contract, separate from exact build identity.
Only explicitly non-executable metadata changes are ignored. New executable code
is not automatically declared safe by a version number or passing smoke tests.
"""
import hashlib
import json
import subprocess
from pathlib import Path

# Explicit root documentation only; never ignore an entire source directory.
DOCS = frozenset({'README.md', 'CHANGELOG.md', 'CHANGES.md', 'RELEASE_NOTES.md'})
LOCK = 'desktop/package-lock.json'
MANIFEST = 'desktop/package.json'
POLICY = 'native-source-contract-v1'


def contract(root: Path, entries: dict[str, str]):
    """Map tracked relative paths/modes to reviewed hashes. Fail on special files."""
    files = {}
    for name, mode in sorted(entries.items()):
        path = root / name
        if mode not in ('100644', '100755') or path.is_symlink() or not path.is_file():
            raise ValueError('SOURCE_SPECIAL_FILE_REVIEW_REQUIRED: ' + name)
        if name in DOCS or name == LOCK:
            continue
        if name == MANIFEST:
            manifest = json.loads(path.read_text(encoding='utf-8'))
            # Exact package version is still in the build identity; major is in
            # the review identity. All other manifest fields remain significant.
            manifest.pop('version', None)
            data = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode('utf-8')
        else:
            data = path.read_bytes()
        files[name] = {'mode': mode, 'sha256': hashlib.sha256(data).hexdigest()}
    if MANIFEST not in files or not {'LICENSE', 'NOTICE', 'TRADEMARK.md'}.issubset(files):
        raise ValueError('SOURCE_CONTRACT_INCOMPLETE')
    return {'policy': POLICY, 'files': files}


def tracked_contract(root: Path):
    raw = subprocess.run(['git', 'ls-files', '--stage', '-z'], cwd=root,
                         stdout=subprocess.PIPE, check=True, timeout=60).stdout
    entries = {}
    for item in raw.split(b'\0'):
        if not item:
            continue
        meta, name = item.split(b'\t', 1)
        mode, _, stage = meta.decode('ascii').split()
        name = name.decode('utf-8')
        if stage != '0' or name in entries or '\\' in name or ':' in name or any(x in ('', '.', '..') for x in name.split('/')):
            raise ValueError('SOURCE_INDEX_REVIEW_REQUIRED')
        entries[name] = mode
    if len({n.casefold() for n in entries}) != len(entries):
        raise ValueError('CASE_COLLIDING_SOURCE_PATHS')
    return contract(root, entries)
