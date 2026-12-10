"""Validate exact user-approved test artifact; never execute its binaries here."""
import json, os, re, shutil, sys, zipfile
from pathlib import Path
from build import ROOT, CFG, sha, output, latest_electron, version
incoming=ROOT/'incoming'; dist=ROOT/'dist'; dist.mkdir(exist_ok=True)
files=list(incoming.rglob('*.zip'))
if len(files)!=1: raise ValueError('Expected exactly one native package')
p=files[0]; expected=os.environ['APPROVED_SHA'].lower().strip()
if not re.fullmatch('[0-9a-f]{64}',expected) or sha(p)!=expected: raise ValueError('APPROVED_SHA256_MISMATCH')
with zipfile.ZipFile(p) as z:
    if z.testzip(): raise ValueError('ZIP_CRC_FAILURE')
    names=z.namelist()
    for f in ['QuillRelay.exe','BUILD-INFO.json','Corresponding-Source.zip','WINDOWS-SMOKE.json','LICENSE','NOTICE','TRADEMARK.md','resources/app.asar']:
        if names.count(f)!=1: raise ValueError('Missing/duplicate file '+f)
    if any(n.startswith('Data/') for n in names): raise ValueError('Packaged user data')
    info=json.loads(z.read('BUILD-INFO.json')); smoke=json.loads(z.read('WINDOWS-SMOKE.json'))
if len(smoke)!=4 or not all(x.get('ok') and x.get('clipboard_roundtrip') and x.get('renderer_ipc') and x.get('electron')==info.get('electron') for x in smoke): raise ValueError('SMOKE_EVIDENCE_MISSING')
if info['builder_repository']!=os.environ['GITHUB_REPOSITORY'] or info['publisher_commit']!=CFG['publisher_commit']: raise ValueError('BUILD_IDENTITY_MISMATCH')
if info.get('revision')!=CFG['revision'] or not info.get('runtime_supported'): raise ValueError('CURRENT_SUPPORTED_BUILD_REQUIRED')
if not info['validation']['windows_smoke']: raise ValueError('WINDOWS_SMOKE_REQUIRED')
ev=version(info['electron']); supported=latest_electron()
if not ev or supported.get(str(ev[0]))!=info['electron']: raise ValueError('ELECTRON_EOL_OR_OUTDATED_PATCH: Production blocked. Update compatible upstream runtime; do not bypass.')
for name,digest in info['builder_files'].items():
    path=(ROOT/name).resolve()
    if not path.is_relative_to(ROOT) or not path.is_file() or sha(path)!=digest: raise ValueError('BUILDER_CHANGED_SINCE_TEST: '+name)
if not re.fullmatch(r'portable-v\d+\.\d+\.\d+-b\d+r\d+-native-[a-f0-9]{16}',info['tag']): raise ValueError('INVALID_TAG')
shutil.copy2(p,dist/p.name); output('tag',info['tag']); output('title',f'QuillRelay {info["desktop_version"]} ({info["revision"]}, Native x64)')
