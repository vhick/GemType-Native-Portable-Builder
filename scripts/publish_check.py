"""Validate native packages without executing binaries; shared by reuse and publisher."""
import json, os, re, sys, zipfile
from pathlib import Path
from build import ROOT, CFG, sha, output, latest_electron, version, builder_files, fingerprint, review_identity, write

REQUIRED = {'QuillRelay.exe','BUILD-INFO.json','Corresponding-Source.zip','WINDOWS-SMOKE.json','LICENSE','NOTICE','TRADEMARK.md','resources/app.asar'}
POST_PLAN = {'supported_electron_latest','runtime_supported','validation','input_sha256','input_id','review_id','tag','filename','runtime_policy'}

def check_identity(info):
    actual=fingerprint({k:v for k,v in info.items() if k not in POST_PLAN})
    if actual!=info['input_sha256'] or actual[:16]!=info['input_id'] or review_identity(info)!=info['review_id']:
        raise ValueError('BUILD_IDENTITY_MISMATCH')
    if not re.fullmatch(r'\d+\.\d+\.\d+',info['desktop_version']): raise ValueError('INVALID_DESKTOP_VERSION')
    if info['tag']!=f'portable-v{info["desktop_version"]}-{CFG["revision"]}-native-{actual}': raise ValueError('INVALID_TAG')
    if info['filename']!=f'{CFG["product"]}-{info["desktop_version"]}-{CFG["revision"]}-native-x64-{actual[:16]}.zip': raise ValueError('INVALID_FILENAME')

def validate(directory, expected_input, expected_sha=None, approved_review=None):
    files=list(directory.iterdir()); packages=[p for p in files if p.suffix=='.zip' and p.is_file()]
    if len(packages)!=1 or {p.name for p in files}!={packages[0].name,'SHA256SUMS.txt'}: raise ValueError('EXPECTED_EXACT_NATIVE_OUTPUT_SET')
    p=packages[0]; digest=sha(p)
    if (directory/'SHA256SUMS.txt').read_bytes()!=f'{digest}  {p.name}\n'.encode(): raise ValueError('CHECKSUM_MISMATCH')
    if expected_sha is not None and digest!=expected_sha: raise ValueError('TRANSFER_SHA256_MISMATCH')
    with zipfile.ZipFile(p) as z:
        if z.testzip(): raise ValueError('ZIP_CRC_FAILURE')
        names=z.namelist()
        if len(set(n.casefold() for n in names))!=len(names) or not REQUIRED.issubset(names): raise ValueError('MISSING_OR_DUPLICATE_PAYLOAD')
        if any(n.startswith(('/', '\\')) or '\\' in n or ':' in n or '..' in n.split('/') or n.split('/')[0].lower()=='data' for n in names): raise ValueError('UNSAFE_ZIP_PATH_OR_USER_DATA')
        info=json.loads(z.read('BUILD-INFO.json')); smoke=json.loads(z.read('WINDOWS-SMOKE.json'))
    check_identity(info)
    if p.name!=info['filename'] or info['input_sha256']!=expected_input or info['builder_repository']!=os.environ['GITHUB_REPOSITORY'] or info['publisher_commit']!=CFG['publisher_commit'] or info['repository']!=CFG['upstream'] or info['revision']!=CFG['revision']: raise ValueError('BUILD_IDENTITY_MISMATCH')
    if info['builder_files']!=builder_files(): raise ValueError('BUILDER_CHANGED_SINCE_TEST')
    if len(smoke)!=4 or not all(x.get('ok') and x.get('clipboard_roundtrip') and x.get('renderer_ipc') and x.get('electron')==info['electron'] for x in smoke): raise ValueError('SMOKE_EVIDENCE_MISSING')
    if not info.get('runtime_supported') or not all(info['validation'].get(k) is True for k in ('windows_smoke','upstream_unit_tests','path_relocation','host_named_path_snapshot','clipboard_roundtrip','renderer_ipc')): raise ValueError('WINDOWS_VALIDATION_REQUIRED')
    ev=version(info['electron']); supported=latest_electron()
    if not ev or supported.get(str(ev[0]))!=info['electron']: raise ValueError('ELECTRON_EOL_OR_OUTDATED_PATCH')
    if approved_review is not None and approved_review.strip()!=info['review_id']: raise ValueError('MANUAL_REVIEW_REQUIRED')
    return info,digest

def main():
    info,digest=validate(ROOT/'incoming',os.environ['EXPECTED_INPUT'],os.environ['EXPECTED_SHA'],os.environ.get('APPROVED_REVIEW',''))
    if info['tag']!=os.environ['EXPECTED_TAG']: raise ValueError('TAG_MISMATCH')
    output('tag',info['tag']); output('title',f'QuillRelay {info["desktop_version"]} ({info["revision"]}, Native x64)')
    output('sha256',digest)
    # Recheck immediately before publishing: never overwrite a conflicting release.
    from release_state import find_release
    existing=find_release(os.environ['GITHUB_REPOSITORY'],info)
    if existing and existing!=digest: raise ValueError('RELEASE_CHANGED_SINCE_BUILD')
    output('already_published',str(bool(existing)).lower())
    write(ROOT/'publish-receipt.json',{'tag':info['tag'],'filename':info['filename'],'digest':digest})

if __name__=='__main__': main()
