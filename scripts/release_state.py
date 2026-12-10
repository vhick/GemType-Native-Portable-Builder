"""Read-only duplicate checks and automatic reuse. No release mutations."""
import json, os, re, shutil, subprocess, tempfile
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

def verify_release(record,plan,sums):
    if record.get('draft') or record.get('prerelease') or MARKER not in (record.get('body') or '') or record.get('tag_name')!=plan['tag']: raise ValueError('RELEASE_TAG_COLLISION_OR_INCOMPLETE')
    assets=record['assets']; by={a['name']:a for a in assets}
    if len(assets)!=2 or set(by)!={plan['filename'],'SHA256SUMS.txt'}: raise ValueError('RELEASE_ASSET_SET_MISMATCH')
    # Shared publisher v1.1.1 emits ONE ASCII space and LF; local test sums use two.
    m=re.fullmatch(rb'([0-9a-f]{64}) '+re.escape(plan['filename'].encode())+rb'\n',sums)
    if not m: raise ValueError('RELEASE_CHECKSUM_FORMAT')
    import hashlib
    for name,digest in [(plan['filename'],m[1].decode()),('SHA256SUMS.txt',hashlib.sha256(sums).hexdigest())]:
        a=by[name]
        if a.get('state')!='uploaded' or a.get('size',0)<=0 or a.get('digest')!='sha256:'+digest: raise ValueError('RELEASE_ASSET_DIGEST_MISMATCH_OR_UNAVAILABLE')
    if by['SHA256SUMS.txt']['size']!=len(sums): raise ValueError('RELEASE_CHECKSUM_SIZE_MISMATCH')
    return m[1].decode()

def reject_bare_tag(repo,tag):
    r=subprocess.run(['gh','api',f'repos/{repo}/git/ref/tags/{tag}'],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
    if r.returncode==0: raise ValueError('EXISTING_TAG_WITHOUT_RELEASE: preserve tag, investigate')
    if not re.search(r'HTTP 404\b',r.stderr,re.I): raise ValueError('TAG_LOOKUP_FAILED: '+r.stderr.strip())

def find_release(repo,plan):
    records=[r for page in pages(f'repos/{repo}/releases?per_page=100') for r in page if r.get('tag_name')==plan['tag']]
    if not records:
        reject_bare_tag(repo,plan['tag']); return None
    if len(records)!=1 or records[0].get('draft') or MARKER not in (records[0].get('body') or ''): raise ValueError('RELEASE_TAG_COLLISION_OR_INCOMPLETE')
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
    review_ok=os.environ.get('APPROVED_REVIEW','').strip()==plan['review_id']
    if publish and os.environ['GITHUB_REF_NAME']!=os.environ['DEFAULT_BRANCH']: raise ValueError('PUBLISH_DEFAULT_BRANCH_ONLY')
    existing=find_release(repo,plan)
    if existing:
        summary(f'Existing managed release verified: {plan["tag"]} (SHA256 `{existing}`). No overwrite.')
    reused=None
    if existing and not force: mode='skip'
    elif not force and (reused:=reuse_test(repo,plan)): mode='reuse'
    else: mode='build'
    # An unchecked/review-blocked/forced existing release remains a test output.
    allowed=publish and review_ok and not existing and mode!='skip'
    if publish and not review_ok and not existing: summary('Production approval missing or changed. Building test output only; review before publishing.')
    if existing and force: summary('Forced rebuild is test-only; existing release remains unchanged.')
    output('mode',mode); output('publish_allowed',str(allowed).lower())
    if reused:
        output('reused_id',reused[0]); output('reused_run',reused[1])
    summary(f'Build identity `{plan["input_sha256"]}`\n\nReview ID `{plan["review_id"]}`\n\nDecision: {mode}; publish allowed: {allowed}.')
    if publish and not review_ok and not existing: summary('Compare source_contract, dependency_review and major versions in BUILD-INFO.json with your last accepted package. A new source commit alone does not invalidate approval.')

if __name__=='__main__': main()
