"""Read-only duplicate checks and automatic reuse. No release mutations."""
import hashlib, json, os, re, shutil, subprocess, tempfile
from pathlib import Path
from build import ROOT, WORK, DIST, read, run, retry, output, sha
from publish_check import validate
MARKER='<!-- portable-release-publisher:managed:v2 -->'

def gh_json(endpoint):
    return json.loads(retry(lambda:run(['gh','api',endpoint],capture=True,timeout=90)))

def pages(endpoint):
    return json.loads(retry(lambda:run(['gh','api','--paginate','--slurp',endpoint],capture=True,timeout=120)))

def summary(text):
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f: f.write(text+'\n')
    print(text,flush=True)

def parse_release_checksum(sums, filename):
    # Only one exact filename and one SHA-256 digest. Accept conventional
    # text/binary separators, optional UTF-8 BOM and LF/CRLF endings. Do not
    # normalize the bytes used for GitHub's checksum-file asset digest.
    if not isinstance(sums, bytes) or len(sums) > 4096:
        raise ValueError('RELEASE_CHECKSUM_FORMAT: invalid checksum file size/type')
    pattern = (rb'(?:\xef\xbb\xbf)?([0-9a-fA-F]{64})[ \t]+(?:\*)?'
               + re.escape(filename.encode('utf-8')) + rb'(?:\r?\n)?')
    match = re.fullmatch(pattern, sums)
    if not match:
        # ASCII repr prevents embedded control characters from affecting logs.
        raise ValueError(f'RELEASE_CHECKSUM_FORMAT: expected one entry for {filename!r}; '
                         f'bytes={len(sums)}, observed={sums[:256]!r}')
    return match[1].decode('ascii').lower()


def verify_release(record,plan,sums):
    if record.get('draft') or record.get('prerelease') or MARKER not in (record.get('body') or '') or record.get('tag_name')!=plan['tag']: raise ValueError('RELEASE_TAG_COLLISION_OR_INCOMPLETE')
    assets=record['assets']; by={a['name']:a for a in assets}
    if len(assets)!=2 or set(by)!={plan['filename'],'SHA256SUMS.txt'}: raise ValueError('RELEASE_ASSET_SET_MISMATCH')
    import hashlib
    # Verify the original checksum file bytes first, regardless of text format.
    checksum_asset=by['SHA256SUMS.txt']
    if checksum_asset.get('size')!=len(sums): raise ValueError('RELEASE_CHECKSUM_SIZE_MISMATCH')
    if checksum_asset.get('state')!='uploaded' or checksum_asset.get('size',0)<=0 or checksum_asset.get('digest')!='sha256:'+hashlib.sha256(sums).hexdigest(): raise ValueError('RELEASE_ASSET_DIGEST_MISMATCH_OR_UNAVAILABLE')
    digest=parse_release_checksum(sums, plan['filename'])
    package=by[plan['filename']]
    if package.get('state')!='uploaded' or package.get('size',0)<=0 or package.get('digest')!='sha256:'+digest: raise ValueError('RELEASE_ASSET_DIGEST_MISMATCH_OR_UNAVAILABLE')
    return digest

def reject_bare_tag(repo,tag):
    r=subprocess.run(['gh','api',f'repos/{repo}/git/ref/tags/{tag}'],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
    if r.returncode==0: raise ValueError('EXISTING_TAG_WITHOUT_RELEASE: preserve tag, investigate')
    if not re.search(r'HTTP 404\b',r.stderr,re.I): raise ValueError('TAG_LOOKUP_FAILED: '+r.stderr.strip())

def find_release(repo,plan):
    records=[r for page in pages(f'repos/{repo}/releases?per_page=100') for r in page if r.get('tag_name')==plan['tag']]
    if not records:
        reject_bare_tag(repo,plan['tag']); return None
    if len(records)!=1 or records[0].get('draft') or MARKER not in (records[0].get('body') or ''): raise ValueError('RELEASE_TAG_COLLISION_OR_INCOMPLETE')
    # The pinned publisher writes exact UTF-8: hash, two spaces, filename, LF.
    # GitHub provides the uploaded checksum asset's SHA256, so the normal path
    # can verify the exact expected bytes without downloading the file again.
    record=records[0]
    assets={a['name']:a for a in record['assets']}
    digest=assets.get(plan['filename'],{}).get('digest') or ''
    if re.fullmatch(r'sha256:[0-9a-f]{64}',digest):
        expected=f'{digest[7:]}  {plan["filename"]}\n'.encode('utf-8')
        if assets.get('SHA256SUMS.txt',{}).get('digest')=='sha256:'+hashlib.sha256(expected).hexdigest():
            return verify_release(record,plan,expected)
    # Legacy formatting: download and verify the original bytes, never ignore
    # a digest mismatch or missing asset metadata.
    with tempfile.TemporaryDirectory() as t:
        retry(lambda:run(['gh','release','download',plan['tag'],'--repo',repo,'--pattern','SHA256SUMS.txt','--dir',t,'--clobber'],timeout=90))
        return verify_release(records[0],plan,(Path(t)/'SHA256SUMS.txt').read_bytes())

def trusted_run(r,repo,branch,head):
    return r.get('conclusion')=='success' and r.get('status')=='completed' and r.get('event')=='workflow_dispatch' and r.get('path')=='.github/workflows/native.yml' and (r.get('head_repository') or {}).get('full_name')==repo and r.get('head_branch')==branch and r.get('head_sha')==head

def reuse_test(repo,plan):
    name='native-validated-'+plan['input_id']
    all_pages=pages(f'repos/{repo}/actions/artifacts?name={name}&per_page=100')
    candidates=sorted([a for page in all_pages for a in page['artifacts'] if a['name']==name and not a['expired']],key=lambda a:a['id'],reverse=True)
    for a in candidates[:10]:
        rid=(a.get('workflow_run') or {}).get('id')
        if not isinstance(rid,int) or rid<=0: continue
        r=gh_json(f'repos/{repo}/actions/runs/{rid}')
        if not trusted_run(r,repo,os.environ['DEFAULT_BRANCH'],os.environ['GITHUB_SHA']): continue
        with tempfile.TemporaryDirectory() as t:
            retry(lambda:run(['gh','run','download',str(rid),'--repo',repo,'--name',name,'--dir',t],timeout=240))
            # Same workflow/commit and exact plan identity; verify the inner ZIP and checksum.
            info,digest=validate(Path(t),plan['input_sha256'])
            DIST.mkdir(exist_ok=True)
            for p in Path(t).iterdir(): shutil.copy2(p,DIST/p.name)
            summary(f'Reused validated test run {rid}; SHA256 `{digest}`. Download: https://github.com/{repo}/actions/runs/{rid}/artifacts/{a["id"]}')
            return (a['id'], rid)
    return False

def main():
    repo=os.environ['GITHUB_REPOSITORY']; plan=read(WORK/'plan.json')
    publish=os.environ.get('WANT_PUBLISH')=='true'; force=os.environ.get('FORCE_REBUILD')=='true'
    if publish and os.environ['GITHUB_REF_NAME']!=os.environ['DEFAULT_BRANCH']: raise ValueError('PUBLISH_DEFAULT_BRANCH_ONLY')
    existing=find_release(repo,plan)
    if existing:
        summary(f'Existing managed release verified: {plan["tag"]} (SHA256 `{existing}`). No overwrite.')
    reused=None
    if existing and not force: mode='skip'
    elif not force and (reused:=reuse_test(repo,plan)): mode='reuse'
    else: mode='build'
    # A forced rebuild of an existing release remains test-only.
    allowed=publish and not existing and mode!='skip'
    if existing and force: summary('Forced rebuild is test-only; existing release remains unchanged.')
    output('mode',mode); output('publish_allowed',str(allowed).lower())
    if reused:
        output('reused_id',reused[0]); output('reused_run',reused[1])
    summary(f'Build identity `{plan["input_sha256"]}`\n\nDecision: {mode}; publish allowed: {allowed}.')

if __name__=='__main__': main()
