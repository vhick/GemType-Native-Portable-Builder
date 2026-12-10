import ast, json, sys, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'scripts'))
from adapt import adapt,replace_once
from build import stable_releases,version,zip_tree,sha
from runtime_policy import supported_patches,choose_runtime,choose_builder,adapt_clipboard,check_source
class BuilderTests(unittest.TestCase):
    def test_release_order(self):
        def r(tag,pre=False,draft=False): return dict(tag_name=tag,prerelease=pre,draft=draft)
        self.assertEqual([x['tag_name'] for x in stable_releases([[r('v1.0.9'),r('v2.0.0',True),r('v1.0.10'),r('v9.0.0',draft=True),r('v4.0.0-beta')]])],['v1.0.10','v1.0.9'])
    def test_patch_drift(self):
        for s in ('none','anchor anchor'):
            with self.assertRaises(ValueError): replace_once(s,'anchor','new')
    def test_versions(self):
        self.assertIsNone(version('v1.2.3-beta')); self.assertEqual(version('v1.2.3'),(1,2,3))
    def test_zip(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t); (p/'a.txt').write_text('a',encoding='utf-8'); zip_tree(p/'a.zip',p,[p/'a.txt']); zip_tree(p/'b.zip',p,[p/'a.txt']); self.assertEqual(sha(p/'a.zip'),sha(p/'b.zip'))
            with zipfile.ZipFile(p/'a.zip') as z:self.assertEqual(z.read('a.txt'),b'a')
    def test_mode_isolation(self):
        wf=(ROOT/'.github/workflows/native.yml').read_text(encoding='utf-8'); self.assertNotIn('installer-engine',wf); self.assertNotIn('Portable-'+'Package-Builder',wf); self.assertEqual(len(list((ROOT/'.github/workflows').glob('*.yml'))),1); self.assertIn('cb64f86ac2d8c67506db5832de07f9ff58cbeaeb',wf)
    def test_explicit_text_encoding(self):
        # Catch locale-dependent pathlib text I/O even on UTF-8 hosts.
        for folder in ('scripts','tests'):
            for file in (ROOT/folder).glob('*.py'):
                for node in ast.walk(ast.parse(file.read_text(encoding='utf-8'))):
                    if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr in ('read_text','write_text'):
                        self.assertTrue(any(k.arg=='encoding' and isinstance(k.value,ast.Constant) and k.value.value=='utf-8' for k in node.keywords),f'{file.name}:{node.lineno}: UTF-8 encoding required')
    def test_adapter_fixture_and_idempotence(self):
        # Synthetic anchor fixture, not a substitute for building the actual tagged source.
        with tempfile.TemporaryDirectory() as t:
            d=Path(t); (d/'assets').mkdir()
            (d/'main.js').write_text("""'use strict';
const REPO_URL = 'https://github.com/riponcm/GemType';
const RELEASES_URL = REPO_URL + '/releases';
function loadSettings(){try {} catch { return { ...DEFAULT_SETTINGS }; }}
function saveSettings(s) {fs.writeFileSync(settingsPath(), JSON.stringify(s, null, 2));}
const credit = 'Made by Matily — matily.org\\n';
if (!app.requestSingleInstanceLock()) app.quit();
  console.log('GemType desktop ready (hotkey: ' + HOTKEY + ')');
""",encoding='utf-8')
            (d/'settings.html').write_text("""<a href="#" id="repo">Source on GitHub</a>
$('repo').addEventListener
$('result').innerHTML = r.ok
    ? '<span class="ok">Key works — you are all set.</span>'
    : '<span class="err">' + r.error + '</span>';""",encoding='utf-8')
            (d/'popup.html').write_text('GemType',encoding='utf-8'); (d/'package.json').write_text(json.dumps({'main':'main.js','scripts':{'pack':'electron-builder --dir','test':'node test/gemini.test.js'},'build':{'files':['main.js','gemini.js','popup.html','settings.html','assets/**/*']}},ensure_ascii=False),encoding='utf-8')
            self.assertIn('—'.encode('utf-8'),(d/'settings.html').read_bytes())
            adapt(d,'user/GemType-builder'); first=(d/'main.js').read_bytes(); adapt(d,'user/GemType-builder'); self.assertEqual(first,(d/'main.js').read_bytes()); self.assertIn(b'https://github.com/user/GemType-builder/releases',first); self.assertIn(b"require('./portable-init')",first); self.assertIn(b'Based on GemType',first)
            self.assertEqual(json.loads((d/'package.json').read_text(encoding='utf-8'))['build']['win']['target'],['dir'])
    def test_support_metadata(self):
        rows=[{'version':v} for v in ['43.9.2','44.12.2','45.6.2','45.7.0','46.0.0-beta.2','47.0.0-nightly.20261208','33.4.11']]
        self.assertEqual(supported_patches(rows),{'43':'43.9.2','44':'44.12.2','45':'45.7.0'})
        with self.assertRaisesRegex(ValueError,'INCOMPLETE'): supported_patches([{'version':'45.7.0'}])
    def test_runtime_migration(self):
        support={'43':'43.9.2','44':'44.12.2','45':'45.7.0'}; available=list(support.values())
        self.assertEqual(choose_runtime(support,['33.4.11'],available,45),('45.7.0','reviewed-migration'))
        self.assertEqual(choose_runtime(support,['44.12.2'],available,45),('44.12.2','upstream-compatible'))
        with self.assertRaisesRegex(ValueError,'SYNC_PENDING'): choose_runtime(support,['33.4.11'],available[:-1],45)
        with self.assertRaisesRegex(ValueError,'NO_REVIEWED'): choose_runtime({'46':'46.1.0','47':'47.1.0','48':'48.0.0'},['33.4.11'],available,45)
    def test_builder_range(self):
        self.assertEqual(choose_builder(['25.1.8','26.18.0','26.18.1','26.19.0','27.0.0','26.20.0-beta.1'],'26.18.1'),'26.19.0')
        with self.assertRaisesRegex(ValueError,'NO_COMPATIBLE'): choose_builder(['26.18.0','27.0.0'],'26.18.1')
    def test_clipboard_adapter(self):
        source = """async function fixture() {
const t = clipboard.readText();
const previousClipboard = clipboard.readText();
clipboard.clear();
if (previousClipboard) clipboard.writeText(previousClipboard);
clipboard.writeText(job.result);
if (job.previousClipboard) clipboard.writeText(job.previousClipboard);
if (currentJob && currentJob.result) clipboard.writeText(currentJob.result);
}"""
        changed=adapt_clipboard(source)
        self.assertEqual(changed.count('await clipboard.'),7)
        self.assertEqual(adapt_clipboard(changed),changed)
        with self.assertRaisesRegex(ValueError,'DRIFT'): adapt_clipboard(source.replace('clipboard.clear();',''))
        with self.assertRaisesRegex(ValueError,'REVIEW'): adapt_clipboard(source+'\nclipboard.readText();')
    def test_source_api_review(self):
        check_source("const {clipboard}=require('electron');",'<script>let x=1;</script>','')
        with self.assertRaisesRegex(ValueError,'API_REVIEW'): check_source('win.loadURL(url);','','')
        with self.assertRaisesRegex(ValueError,'RENDERER_DEPENDENCY'): check_source('','<script src="remote.js"></script>','')
    @staticmethod
    def native_source_digest(data):
        # Normalize only Git's CRLF conversion; all other bytes remain significant.
        import hashlib
        return hashlib.sha256(data.replace(b'\r\n', b'\n')).hexdigest()
    def test_native_storage_unchanged(self):
        self.assertEqual(self.native_source_digest((ROOT/'scripts/portable-init.js').read_bytes()), '5f8c3c18ed50373afc97435d929f4f411291cb9be02a248c61189361a784a8cd')
    def test_native_storage_line_endings(self):
        import hashlib
        data=(ROOT/'scripts/portable-init.js').read_bytes().replace(b'\r\n', b'\n')
        windows=data.replace(b'\n', b'\r\n')
        self.assertEqual(hashlib.sha256(windows).hexdigest(), '7dec1cb7ad43b42d21100d5c7fda2c15ef2d41a8c2507893fae840bcf275982b')
        self.assertEqual(self.native_source_digest(data), self.native_source_digest(windows))
        self.assertNotEqual(self.native_source_digest(data), self.native_source_digest(data+b'// changed\n'))
        self.assertNotEqual(self.native_source_digest(data), self.native_source_digest(data+b'\r'))
    def test_repository_line_ending_policy(self):
        attrs=(ROOT/'.gitattributes').read_text(encoding='utf-8').splitlines()
        for rule in ('* text=auto', '*.js text eol=lf', '*.py text eol=lf', '*.yml text eol=lf', '*.json text eol=lf', '*.png binary', '*.ico binary'):
            self.assertIn(rule,attrs)
if __name__=='__main__':unittest.main()
