import json, sys, tempfile, unittest, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'scripts'))
from adapt import adapt,replace_once
from build import stable_releases,version,zip_tree,sha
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
            p=Path(t); (p/'a.txt').write_text('a'); zip_tree(p/'a.zip',p,[p/'a.txt']); zip_tree(p/'b.zip',p,[p/'a.txt']); self.assertEqual(sha(p/'a.zip'),sha(p/'b.zip'))
            with zipfile.ZipFile(p/'a.zip') as z:self.assertEqual(z.read('a.txt'),b'a')
    def test_mode_isolation(self):
        wf=(ROOT/'.github/workflows/native.yml').read_text(); self.assertNotIn('installer-engine',wf); self.assertNotIn('Portable-'+'Package-Builder',wf); self.assertEqual(len(list((ROOT/'.github/workflows').glob('*.yml'))),1); self.assertIn('cb64f86ac2d8c67506db5832de07f9ff58cbeaeb',wf)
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
    : '<span class="err">' + r.error + '</span>';""")
            (d/'popup.html').write_text('GemType'); (d/'package.json').write_text(json.dumps({'main':'main.js','scripts':{'pack':'electron-builder --dir','test':'node test/gemini.test.js'},'build':{'files':['main.js','gemini.js','popup.html','settings.html','assets/**/*']}}))
            adapt(d,'user/GemType-builder'); first=(d/'main.js').read_bytes(); adapt(d,'user/GemType-builder'); self.assertEqual(first,(d/'main.js').read_bytes()); self.assertIn(b'https://github.com/user/GemType-builder/releases',first); self.assertIn(b"require('./portable-init')",first); self.assertIn(b'Based on GemType',first)
            self.assertEqual(json.loads((d/'package.json').read_text())['build']['win']['target'],['dir'])
if __name__=='__main__':unittest.main()
