"""Resolve, build, test and package the audited Electron desktop source."""
import hashlib, json, os, re, shutil, struct, subprocess, sys, time, zipfile
from pathlib import Path
from urllib.request import urlopen
from adapt import adapt
from source_review import tracked_contract
from runtime_policy import supported_patches, choose_runtime, choose_builder, check_source, adapt_clipboard
ROOT=Path(__file__).resolve().parents[1]; WORK=ROOT/'work'; SRC=WORK/'source'; DIST=ROOT/'dist'; EVID=ROOT/'evidence'
CFG=json.loads((ROOT/'config.json').read_text(encoding='utf-8')); NAME=CFG['product']; PUB=CFG['publisher_commit']

def run(args,cwd=ROOT,capture=False,timeout=180,env=None):
    args=[str(x) for x in args]
    if os.name=='nt' and args[0]=='npm':
        npm=shutil.which('npm.cmd'); node=shutil.which('node.exe')
        if not npm or not node: raise ValueError('NPM_OR_NODE_NOT_FOUND')
        cli=Path(npm).parent/'node_modules/npm/bin/npm-cli.js'
        if not cli.is_file(): raise ValueError('NPM_CLI_LAYOUT_REVIEW_REQUIRED')
        args=[node,str(cli),*args[1:]]
    print('>', ' '.join(args),flush=True)
    return subprocess.run(args,cwd=cwd,check=True,text=True,encoding='utf-8',errors='replace',stdout=subprocess.PIPE if capture else None,timeout=timeout,env=env).stdout.strip() if capture else subprocess.run(args,cwd=cwd,check=True,timeout=timeout,env=env)
def retry(fn):
    for i in range(3):
        try: return fn()
        except (OSError, subprocess.SubprocessError) as e:
            if i==2: raise
            print(f'Retry {i+1}: {type(e).__name__}'); time.sleep(2**i)
def read(p): return json.loads(p.read_text(encoding='utf-8'))
def write(p,obj): p.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')
def sha(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def version(v):
    m=re.fullmatch(r'v?(\d+)\.(\d+)\.(\d+)',v)
    return tuple(map(int,m.groups())) if m else None
def stable_releases(pages):
    return sorted([r for page in pages for r in page if not r['draft'] and not r['prerelease'] and version(r['tag_name'])],key=lambda r:version(r['tag_name']),reverse=True)
def output(key,val):
    if '\n' in str(val) or '\r' in str(val): raise ValueError('Invalid output')
    if os.getenv('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'],'a',encoding='utf-8') as f:f.write(f'{key}={val}\n')
    else: print(key,val)
def resolve():
    if WORK.exists(): raise ValueError('Remove generated work directory before a fresh local run')
    WORK.mkdir(); EVID.mkdir(exist_ok=True); SRC.mkdir()
    pages=json.loads(retry(lambda:run(['gh','api','--paginate','--slurp',f'repos/{CFG["upstream"]}/releases?per_page=100'],capture=True)))
    releases=stable_releases(pages)
    if not releases: raise ValueError('NO_STABLE_RELEASE')
    run(['git','init','-q'],SRC); run(['git','config','core.autocrlf','false'],SRC); run(['git','remote','add','origin',f'https://github.com/{CFG["upstream"]}.git'],SRC)
    selected=None
    for r in releases[:12]:
        tag=r['tag_name']; retry(lambda:run(['git','fetch','--depth=1','--no-tags','origin',f'refs/tags/{tag}'],SRC,timeout=180))
        commit=run(['git','rev-parse','FETCH_HEAD^{commit}'],SRC,True)
        try: raw=run(['git','show',commit+':desktop/package.json'],SRC,True)
        except subprocess.CalledProcessError: continue
        p=json.loads(raw)
        if not version(p.get('version','')): raise ValueError('UNRECOGNIZED_DESKTOP_VERSION')
        selected=(tag,commit,p); break
    if not selected: raise ValueError('NO_DESKTOP_RELEASE')
    tag,commit,p=selected; run(['git','checkout','--detach',commit],SRC)
    if (SRC/'.gitmodules').exists(): raise ValueError('SUBMODULE_REVIEW_REQUIRED')
    if not all((SRC/x).is_file() for x in ['LICENSE','NOTICE','TRADEMARK.md']): raise ValueError('LICENSE_REVIEW_REQUIRED')
    d=SRC/'desktop'; dep=p.get('devDependencies',{}); 
    if 'electron' not in dep or 'electron-builder' not in dep or p.get('main')!='main.js': raise ValueError('ECOSYSTEM_CHANGED')
    if any((d/x).exists() for x in ['pnpm-lock.yaml','yarn.lock','bun.lock','bun.lockb','npm-shrinkwrap.json','.npmrc']) or (SRC/'.npmrc').exists(): raise ValueError('PACKAGE_MANAGER_REVIEW_REQUIRED')
    pm=p.get('packageManager','');
    if pm and not pm.startswith('npm@'): raise ValueError('PACKAGE_MANAGER_REVIEW_REQUIRED')
    n=p.get('engines',{}).get('node') or CFG['default_node']
    for path in [d/'.nvmrc',d/'.node-version',SRC/'.nvmrc',SRC/'.node-version']:
        if path.is_file(): n=path.read_text(encoding='utf-8').strip(); break
    if not re.fullmatch(r'[0-9v.xX*<>=~^ |.-]+',n): raise ValueError('NODE_RANGE_REVIEW_REQUIRED')
    rec={'repository':CFG['upstream'],'release_tag':tag,'commit':commit,'desktop_version':p['version'],'declared_dependencies':dep,'node_request':n,'package_manager':pm,'publisher_commit':PUB,'revision':CFG['revision'],'builder_repository':os.environ['GITHUB_REPOSITORY']}
    write(WORK/'source.json',rec); output('node',n)

def zip_tree(path,base,files):
    with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=6,allowZip64=True) as z:
        for f in sorted(files,key=lambda x:x.relative_to(base).as_posix()):
            if f.is_symlink(): raise ValueError('Unexpected symlink: '+str(f))
            rel=f.relative_to(base).as_posix(); info=zipfile.ZipInfo(rel,(2020,1,1,0,0,0)); info.compress_type=zipfile.ZIP_DEFLATED
            with f.open('rb') as src,z.open(info,'w',force_zip64=True) as dst: shutil.copyfileobj(src,dst)
    with zipfile.ZipFile(path) as z:
        if z.testzip(): raise ValueError('ZIP_CRC_FAILURE')
def pe(exe):
    with exe.open('rb') as f:
        if f.read(2)!=b'MZ': raise ValueError('Missing MZ')
        f.seek(60); offset=struct.unpack('<I',f.read(4))[0]; f.seek(offset)
        if f.read(4)!=b'PE\0\0' or struct.unpack('<H',f.read(2))[0]!=0x8664: raise ValueError('Not Windows x64 PE')
def host_snapshot():
    result={}
    for key in ['APPDATA','LOCALAPPDATA','PROGRAMDATA','TEMP']:
        if not os.getenv(key): continue
        base=Path(os.environ[key]);
        for p in base.iterdir():
            if any(x in p.name.lower() for x in ['gemtype','quillrelay','gemtype-desktop','electron','crashpad']):
                result[str(p)]=sorted(str(f.relative_to(p)) for f in p.rglob('*')) if p.is_dir() else [str(p.stat().st_size)]
    return result

def smoke(stage):
    before=host_snapshot(); a=WORK/'smoke first'; b=WORK/'smoke relocated'; shutil.copytree(stage,a)
    results=[]
    def launch(folder,mode):
        path=folder/'Data'/'native-self-test.json'; path.unlink(missing_ok=True)
        exe=folder/(NAME+'.exe'); p=subprocess.Popen([str(exe),'--native-self-test='+mode],cwd=WORK)
        try: code=p.wait(timeout=55)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill','/PID',str(p.pid),'/T','/F'],timeout=20); raise
        if code or not path.is_file(): raise ValueError('WINDOWS_SMOKE_NO_RESULT: '+str(code))
        r=read(path)
        if not r.get('ok'): raise ValueError('WINDOWS_SMOKE_FAILED: '+str(r))
        for actual in r['paths'].values():
            if not Path(actual).resolve().is_relative_to((folder/'Data').resolve()): raise ValueError('PATH_ESCAPE')
        results.append(r)
    launch(a,'write'); launch(a,'read'); a.rename(b); launch(b,'read')
    # Real drive-letter alias where available. Windows may resolve physical path.
    drive=next((c+':' for c in 'ZYXWVUTSRQP' if not Path(c+':/').exists()),None)
    if not drive: raise ValueError('NO_FREE_DRIVE_FOR_RELOCATION_TEST')
    run(['subst',drive,str(b)])
    try: launch(Path(drive+'/'),'read')
    finally: run(['subst',drive,'/D'])
    after=host_snapshot(); write(EVID/'host-paths.json',{'before':before,'after':after})
    if before!=after:
        print('Changed named host paths:', json.dumps(sorted(k for k in set(before)|set(after) if before.get(k)!=after.get(k))))
        raise ValueError('HOST_PATH_CHANGE_REQUIRES_REVIEW (see workflow log)')
    write(EVID/'runtime.json',results); return results

def latest_electron():
    def get():
        with urlopen('https://releases.electronjs.org/releases.json',timeout=30) as f:return json.load(f)
    return supported_patches(retry(get))
def align_runtime(d, rec, env):
    supported=latest_electron()
    manifest=read(d/'package.json'); deps=manifest['devDependencies']
    for name in ('electron','electron-builder'):
        if not re.fullmatch(r'[0-9v.xX*<>=~^ |.-]+',deps[name]): raise ValueError('DEPENDENCY_RANGE_REVIEW_REQUIRED: '+name)
    def npm_view(spec, field):
        raw=retry(lambda:run(['npm','view',spec,field,'--json'],d,True,timeout=120,env=env))
        return json.loads(raw) if raw else ({} if field=='engines' else [])
    # npm itself interprets upstream semver. Only registry packages and exact stable pins are accepted.
    declared=npm_view('electron@'+deps['electron'],'version')
    published=npm_view('electron','versions')
    target,reason=choose_runtime(supported,declared,published,CFG['reviewed_electron_max'])
    builder=choose_builder(npm_view('electron-builder','versions'),CFG['minimum_electron_builder'])
    check_source(*( (d/name).read_text(encoding='utf-8') for name in ('main.js','popup.html','settings.html')))
    main=d/'main.js'; main.write_text(adapt_clipboard(main.read_text(encoding='utf-8')),encoding='utf-8')
    original={k:deps[k] for k in ('electron','electron-builder')}
    deps.update({'electron':target,'electron-builder':builder})
    write(d/'package.json',manifest)
    lock=d/'package-lock.json'
    if lock.exists():
        rec['upstream_lock_sha256']=sha(lock)
        # Preserve existing unrelated lock entries, let npm reconcile only necessary dependencies.
    rec['runtime_policy']={'supported_at_resolution':supported,'reason':reason,'original':original,'selected':dict(electron=target,electron_builder=builder),'builder_engines':npm_view('electron-builder@'+builder,'engines'),'electron_engines':npm_view('electron@'+target,'engines')}
    write(EVID/'runtime-policy.json',rec['runtime_policy'])
    retry(lambda:run(['npm','install','--package-lock-only','--ignore-scripts','--no-audit','--no-fund'],d,timeout=480,env=env))
    return target,builder

def clean_env():
    env=os.environ.copy(); env.update({'npm_config_registry':'https://registry.npmjs.org/','npm_config_engine_strict':'true','CSC_IDENTITY_AUTO_DISCOVERY':'false','npm_config_audit':'false','npm_config_fund':'false'})
    for k in ['GH_TOKEN','GITHUB_TOKEN','NODE_AUTH_TOKEN','NPM_TOKEN']: env.pop(k,None)
    return env

def builder_files():
    files={p.relative_to(ROOT).as_posix():sha(p) for folder in ['scripts','assets','.github/workflows','tests','docs'] for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
    for name in ['config.json','.gitattributes','.gitignore','README.md']: files[name]=sha(ROOT/name)
    return files

def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()

def dependency_review(lock):
    # Track package topology, version family, registry package path and security-
    # relevant lock metadata. Exact integrity/patch versions remain in lock_sha256.
    result={}
    for name,p in lock['packages'].items():
        if not name: continue
        raw=p.get('version',''); v=version(raw)
        if not v:
            if not re.fullmatch(r'\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?',raw): raise ValueError('DEPENDENCY_VERSION_REVIEW_REQUIRED: '+name)
            family=raw
        else: family=f'{v[0]}.{v[1]}' if v[0]==0 else str(v[0])
        resolved=p.get('resolved','')
        suffix='-'+raw+'.tgz'
        source=resolved[:-len(suffix)]+'-{version}.tgz' if resolved.endswith(suffix) else resolved
        result[name]={'family':family,'source':source,'metadata':{k:p[k] for k in ('name','license','hasInstallScript','hasShrinkwrap','bin','os','cpu','libc','optional','devOptional','inBundle','link') if k in p}}
    return result

def review_identity(rec):
    # Exact source commit remains in input_sha256, not the compatibility boundary.
    return fingerprint({'source_contract':rec['source_contract'],'desktop_major':version(rec['desktop_version'])[0],'release_major':version(rec['release_tag'])[0],'builder_files':rec['builder_files'],'repository':rec['builder_repository'],'electron_major':version(rec['electron'])[0],'packager_major':version(rec['electron_builder'])[0],'node_major':version(rec['node'])[0],'npm_major':version(rec['npm'])[0],'dependency_review':rec['dependency_review']})

def prepare():
    if os.name!='nt': raise ValueError('Windows runner required')
    rec=read(WORK/'source.json'); d=SRC/'desktop'; original=read(d/'package.json');
    # Review pristine tracked files before modifying or executing upstream code.
    rec['source_contract']=tracked_contract(SRC)
    # Preserve upstream tracked source before modifications.
    run(['git','archive','--format=zip','-o',WORK/'upstream-source.zip',rec['commit']],SRC)
    for f in ['LICENSE','NOTICE','TRADEMARK.md']: shutil.copy2(SRC/f,d/f)
    adapt(d,rec['builder_repository'])
    env=clean_env()
    run(['npm','test'],d,timeout=120,env=env)
    lock=d/'package-lock.json'; rec['lock_origin']='upstream-reconciled' if lock.exists() else 'generated'
    target,builder=align_runtime(d,rec,env)
    lk=read(lock)
    for k,p in lk.get('packages',{}).items():
        if k and (not p.get('resolved','').startswith('https://registry.npmjs.org/') or not p.get('integrity')): raise ValueError('UNVERIFIED_NPM_SOURCE: '+k)
    if not lk.get('packages'): raise ValueError('LOCK_FORMAT_UNSUPPORTED')
    rec['lock_sha256']=sha(lock); rec['node']=run(['node','--version'],capture=True); rec['npm']=run(['npm','--version'],capture=True);
    if rec['package_manager'] and rec['package_manager'].split('@',1)[1]!=rec['npm']: raise ValueError('NPM_VERSION_REVIEW_REQUIRED: '+rec['package_manager'])
    rec['runner_image']=os.getenv('ImageVersion','unknown'); rec['python']=sys.version.split()[0]
    rec['electron']=lk['packages']['node_modules/electron']['version']; rec['electron_builder']=lk['packages']['node_modules/electron-builder']['version'];
    if rec['electron']!=target or rec['electron_builder']!=builder: raise ValueError('RESOLVED_RUNTIME_MISMATCH')
    rec['dependency_review']=dependency_review(lk)
    rec['builder_files']=builder_files()
    # Only actual selected inputs determine duplicate identity, not changing support metadata.
    identity={k:v for k,v in rec.items() if k!='runtime_policy'}
    rec['input_sha256']=fingerprint(identity); rec['input_id']=rec['input_sha256'][:16]
    rec['review_id']=review_identity(rec)
    rec['tag']=f'portable-v{rec["desktop_version"]}-{CFG["revision"]}-native-{rec["input_sha256"]}'
    rec['filename']=f'{NAME}-{rec["desktop_version"]}-{CFG["revision"]}-native-x64-{rec["input_id"]}.zip'
    write(WORK/'plan.json',rec); write(EVID/'plan.json',rec)
    for k in ('tag','input_id','input_sha256','review_id','filename'): output(k,rec[k])
    print('Compatibility source contract SHA256:',fingerprint(rec['source_contract']))
    print('Dependency compatibility SHA256:',fingerprint(rec['dependency_review']))


def build():
    if os.name!='nt': raise ValueError('Windows runner required')
    rec=read(WORK/'plan.json'); d=SRC/'desktop'; lock=d/'package-lock.json'; env=clean_env()
    target,builder=rec['electron'],rec['electron_builder']
    if sha(lock)!=rec['lock_sha256'] or builder_files()!=rec['builder_files']: raise ValueError('PREPARED_INPUT_CHANGED')
    retry(lambda:run(['npm','ci','--no-audit','--no-fund'],d,timeout=720,env=env))
    if sha(lock)!=rec['lock_sha256']: raise ValueError('LOCK_CHANGED_DURING_INSTALL')
    # Electron >=42 downloads on demand; electron-builder can acquire the distribution itself.
    # Pin actual version from the reconciled lock so no transitive selection can replace it.
    for pkg,expected in [('electron',target),('electron-builder',builder)]:
        if read(d/'node_modules'/pkg/'package.json')['version']!=expected: raise ValueError('INSTALLED_VERSION_MISMATCH: '+pkg)
    for f in ['main.js','portable-init.js','self-test.js']: run(['node','--check',f],d)
    run(['npm','run','pack','--','--win','--x64','--publish','never'],d,timeout=900,env=env)
    candidates=[p for p in (d/'native-output').rglob(NAME+'.exe') if (p.parent/'resources'/'app.asar').is_file()]
    if len(candidates)!=1: raise ValueError('PACKAGED_EXECUTABLE_DISCOVERY_FAILED')
    stage=candidates[0].parent; pe(candidates[0]);
    for f in ['resources/app.asar','icudtl.dat','resources.pak','LICENSE.electron.txt','LICENSES.chromium.html']:
        if not (stage/f).is_file(): raise ValueError('MISSING_RUNTIME_FILE: '+f)
    if (stage/'Data').exists(): raise ValueError('Unexpected profile in pristine output')
    results=smoke(stage)
    if any(r.get('electron')!=target or not r.get('clipboard_roundtrip') or not r.get('renderer_ipc') for r in results): raise ValueError('RUNTIME_FUNCTIONALITY_MISMATCH')
    rec['supported_electron_latest']=latest_electron()
    ev=version(rec['electron']); rec['runtime_supported']=rec['supported_electron_latest'].get(str(ev[0]))==rec['electron']
    if not rec['runtime_supported']: raise ValueError('ELECTRON_PATCH_CHANGED_DURING_BUILD: start a fresh run')
    rec['validation']={'upstream_unit_tests':True,'windows_smoke':True,'path_relocation':True,'host_named_path_snapshot':True,'clipboard_roundtrip':True,'renderer_ipc':True,'manual_full_runtime':'required','signing':'unsigned'}
    rec['tag']=f'portable-v{rec["desktop_version"]}-{CFG["revision"]}-native-{rec["input_sha256"]}'
    # Complete corresponding source: pristine tracked upstream, changed files, lock, builder scripts.
    sourcepack=WORK/'corresponding'; sourcepack.mkdir(); shutil.copy2(WORK/'upstream-source.zip',sourcepack/'upstream-source.zip')
    overlay=sourcepack/'modified-desktop'; overlay.mkdir()
    for f in ['main.js','settings.html','popup.html','portable-init.js','self-test.js','package.json','package-lock.json','LICENSE','NOTICE','TRADEMARK.md']: shutil.copy2(d/f,overlay/f)
    (overlay/'assets').mkdir()
    for f in ['icon.png','icon.ico','tray.png','tray@2x.png']: shutil.copy2(d/'assets'/f,overlay/'assets'/f)
    for folder in ['scripts','assets','docs','.github','tests']: shutil.copytree(ROOT/folder,sourcepack/'builder'/folder,ignore=shutil.ignore_patterns('__pycache__'))
    for f in ['config.json','README.md','.gitattributes','.gitignore']: shutil.copy2(ROOT/f,sourcepack/'builder'/f)
    zip_tree(stage/'Corresponding-Source.zip',sourcepack,[p for p in sourcepack.rglob('*') if p.is_file()])
    for f in ['LICENSE','NOTICE','TRADEMARK.md']: shutil.copy2(SRC/f,stage/f)
    shutil.copy2(ROOT/'docs'/'USER-GUIDE.md',stage/'READ-ME.md'); write(stage/'BUILD-INFO.json',rec)
    shutil.copy2(EVID/'runtime.json',stage/'WINDOWS-SMOKE.json'); DIST.mkdir(exist_ok=True)
    dest=DIST/rec['filename']; zip_tree(dest,stage,[p for p in stage.rglob('*') if p.is_file()])
    write(EVID/'build-info.json',rec); shutil.copy2(lock,EVID/'package-lock.json'); (DIST/'SHA256SUMS.txt').write_bytes(f'{sha(dest)}  {dest.name}\n'.encode()); print('APPROVAL SHA256:',sha(dest)); output('sha256',sha(dest))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a',encoding='utf-8') as f:f.write(f'### Native test package\nDesktop {rec["desktop_version"]}; upstream {rec["release_tag"]}; Electron {rec["electron"]}; supported latest patch: {rec["runtime_supported"]}\n\nSHA256: `{sha(dest)}`\n\nReview ID: `{rec["review_id"]}`. See docs/PRODUCTION.md before approving.\n')

if __name__=='__main__': {'resolve':resolve,'prepare':prepare,'build':build}[sys.argv[1]]()
