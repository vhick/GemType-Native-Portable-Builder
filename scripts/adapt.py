"""Targeted adapter for the audited desktop source family. Fail closed on drift."""
import json, re, shutil
from pathlib import Path
KIT=Path(__file__).resolve().parents[1]
NAME='QuillRelay'
CREDIT='Based on GemType by Ripon Chandra Malo (Matily)'
def replace_once(s, old, new):
    if s.count(old)!=1: raise ValueError('ADAPTER_DRIFT: '+old[:90])
    return s.replace(old,new,1)
def adapt(desktop, repo):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo): raise ValueError('Bad repository identity')
    main=desktop/'main.js'; s=main.read_text(encoding='utf-8')
    if '// QUILLRELAY_NATIVE_V1' in s:
        if not all((desktop/x).is_file() for x in ('portable-init.js','self-test.js')): raise ValueError('Partial adapter')
        return
    if re.search(r'app\.(?:setPath|setLoginItemSettings)|autoUpdater|crashReporter\.start|app\.setAsDefaultProtocolClient',s): raise ValueError('NEW_STORAGE_OR_INTEGRATION_REVIEW_REQUIRED')
    s=replace_once(s,"'use strict';","'use strict';\n// QUILLRELAY_NATIVE_V1\nrequire('./portable-init');")
    s=replace_once(s,"const RELEASES_URL = REPO_URL + '/releases';",f"const RELEASES_URL = 'https://github.com/{repo}/releases';")
    s=replace_once(s,"catch { return { ...DEFAULT_SETTINGS }; }","catch (e) { if (e.code !== 'ENOENT') throw e; return { ...DEFAULT_SETTINGS }; }")
    s=replace_once(s,"fs.writeFileSync(settingsPath(), JSON.stringify(s, null, 2));","const dest = settingsPath();\n  const temp = dest + '.new';\n  fs.writeFileSync(temp, JSON.stringify(s, null, 2), { mode: 0o600 });\n  fs.renameSync(temp, dest);")
    s=replace_once(s,"if (!app.requestSingleInstanceLock()) app.quit();","if (!app.requestSingleInstanceLock()) app.exit(0);")
    s=replace_once(s,"'Made by Matily — matily.org\\n'",repr(CREDIT+'\nhttps://github.com/riponcm/GemType\nUnofficial modified build; not endorsed by Matily.\n'))
    # Rebrand visible text without changing original URL or required attribution.
    s=s.replace(f'https://github.com/{repo}/releases','@@BUILDER_RELEASES@@').replace(CREDIT,'@@CREDIT@@').replace('https://github.com/riponcm/GemType','@@UPSTREAM@@').replace('GemType',NAME).replace('@@CREDIT@@',CREDIT).replace('@@UPSTREAM@@','https://github.com/riponcm/GemType').replace('@@BUILDER_RELEASES@@',f'https://github.com/{repo}/releases')
    # Match end of audited startup, not a line number.
    anchor="  console.log('QuillRelay desktop ready (hotkey: ' + HOTKEY + ')');"
    s=replace_once(s,anchor,anchor+"\n  if (process.argv.some(a => a.startsWith('--native-self-test='))) {\n    require('./self-test')(loadSettings, saveSettings, popup, settingsWin, ok);\n  }")
    main.write_text(s,encoding='utf-8')
    settings=desktop/'settings.html'; h=settings.read_text(encoding='utf-8').replace('GemType',NAME).replace('Made by <a','Upstream: <a')
    h=replace_once(h,'<a href="#" id="repo">Source on GitHub</a>',f'<a href="#" id="repo">Upstream source</a><p>{CREDIT} — <a href="#" id="upstreamCredit">GitHub</a>. Unofficial modified build; not endorsed by Matily.</p>')
    h=replace_once(h,"$('repo').addEventListener", "$('upstreamCredit').addEventListener('click', (e) => { e.preventDefault(); ipcRenderer.send('app:open', 'repo'); });\n$('repo').addEventListener")
    h=replace_once(h,"$('result').innerHTML = r.ok\n    ? '<span class=\"ok\">Key works — you are all set.</span>'\n    : '<span class=\"err\">' + r.error + '</span>';", "$('result').textContent = r.ok ? 'Key works — you are all set.' : String(r.error);")
    settings.write_text(h,encoding='utf-8')
    popup=desktop/'popup.html'; popup.write_text(popup.read_text(encoding='utf-8').replace('GemType',NAME),encoding='utf-8')
    for name in ('portable-init.js','self-test.js'): shutil.copy2(KIT/'scripts'/name,desktop/name)
    for name in ('icon.png','icon.ico','tray.png','tray@2x.png'): shutil.copy2(KIT/'assets'/name,desktop/'assets'/name)
    p=desktop/'package.json'; m=json.loads(p.read_text(encoding='utf-8'))
    if m.get('main')!='main.js' or m.get('dependencies') or m.get('optionalDependencies') or m.get('scripts',{}).get('pack')!='electron-builder --dir' or m.get('scripts',{}).get('test')!='node test/gemini.test.js': raise ValueError('MANIFEST_DRIFT: runtime dependencies or entry point need review')
    if m.get('build',{}).get('files')!=['main.js','gemini.js','popup.html','settings.html','assets/**/*']: raise ValueError('MANIFEST_DRIFT: build files changed')
    # Keep npm package name unchanged to remain compatible with upstream lockfile.
    m['description']='QuillRelay — independent portable writing assistant'; m['productName']=NAME
    m['build']={'appId':'org.quillrelay.native','productName':NAME,'directories':{'output':'native-output','buildResources':'assets'},'files':['main.js','gemini.js','popup.html','settings.html','portable-init.js','self-test.js','assets/icon.png','assets/tray.png','assets/tray@2x.png'],'win':{'target':['dir'],'icon':'assets/icon.ico'},'asar':True}
    p.write_text(json.dumps(m,indent=2)+'\n',encoding='utf-8')
