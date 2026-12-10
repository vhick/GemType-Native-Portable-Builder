import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from source_review import contract, tracked_contract
from cleanup_artifact import verify_artifact, verify_and_delete, selected, positive
from build import review_identity, fingerprint, dependency_review
from test_production import fixture


class SmartApprovalTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name); self.entries={}
        for n,t in {'LICENSE':'license','NOTICE':'notice','TRADEMARK.md':'policy','README.md':'docs','desktop/main.js':'app code','desktop/gemini.js':'api code','desktop/settings.html':'<p>UI</p>','desktop/package.json':json.dumps({'version':'0.1.5','main':'main.js','scripts':{'pack':'electron-builder --dir'}}),'desktop/package-lock.json':'old lock'}.items():
            self.put(n,t)

    def put(self,n,t):
        p=self.root/n; p.parent.mkdir(parents=True,exist_ok=True); p.write_text(t,encoding='utf-8'); self.entries[n]='100644'

    def test_documentation_and_version_only(self):
        b=contract(self.root,self.entries)
        self.put('README.md','new docs'); self.put('CHANGELOG.md','release notes')
        self.put('desktop/package.json',json.dumps({'version':'0.2.0','main':'main.js','scripts':{'pack':'electron-builder --dir'}}))
        self.put('desktop/package-lock.json','new resolved lock')
        self.assertEqual(contract(self.root,self.entries),b)
        rec=dict(fixture(),source_contract=b)
        changed=dict(rec,commit='b'*40,desktop_version='0.2.0',release_tag='v1.1.0')
        self.assertEqual(review_identity(rec),review_identity(changed))
        self.assertNotEqual(fingerprint(rec),fingerprint(changed))

    def test_code_storage_api_and_license_changes_review(self):
        for name in ('desktop/main.js','desktop/gemini.js','desktop/settings.html','LICENSE','NOTICE','TRADEMARK.md'):
            with self.subTest(name=name):
                b=contract(self.root,self.entries); old=(self.root/name).read_text(encoding='utf-8')
                self.put(name,old+' changed'); self.assertNotEqual(contract(self.root,self.entries),b); self.put(name,old)

    def test_new_file_and_manifest_hook_review(self):
        b=contract(self.root,self.entries)
        self.put('desktop/other.js','new storage integration'); self.assertNotEqual(contract(self.root,self.entries),b)
        del self.entries['desktop/other.js']; (self.root/'desktop/other.js').unlink()
        self.put('desktop/package.json',json.dumps({'version':'0.1.5','main':'main.js','scripts':{'pack':'electron-builder --dir','prepack':'unknown'}}))
        self.assertNotEqual(contract(self.root,self.entries),b)

    def test_special_files_rejected(self):
        self.entries['README.md']='120000'
        with self.assertRaisesRegex(ValueError,'SPECIAL_FILE'): contract(self.root,self.entries)

    def test_dependency_source_and_install_script_contract(self):
        def dep(version, package='a', **extra):
            return dependency_review({'packages':{'node_modules/a':{'version':version,'resolved':f'https://registry.npmjs.org/{package}/-/{package}-{version}.tgz',**extra}}})
        base=dep('1.2.3',license='MIT')
        self.assertEqual(base,dep('1.3.0',license='MIT'))
        for change in (dep('2.0.0',license='MIT'),dep('1.2.4',package='other',license='MIT'),dep('1.2.4',license='GPL-3.0'),dep('1.2.4',license='MIT',hasInstallScript=True)):
            self.assertNotEqual(base,change)

    def test_git_index_contract(self):
        import subprocess
        for args in (['git','init','-q'],['git','config','core.autocrlf','false'],['git','add','.']):
            subprocess.run(args,cwd=self.root,check=True,timeout=20)
        self.assertEqual(tracked_contract(self.root),contract(self.root,self.entries))


class StorageTests(unittest.TestCase):
    def artifact(self):
        return {'id':123,'name':'native-transfer-456-1','expired':False,'workflow_run':{'id':456,'head_sha':'a','head_branch':'main'}}

    def test_artifact_exact_ownership(self):
        rec=self.artifact(); args=(123,456,rec['name'],'a','main')
        verify_artifact(rec,*args)
        for bad in (dict(rec,id=99),dict(rec,name='unrelated'),dict(rec,expired=True),dict(rec,workflow_run={'id':999}),dict(rec,workflow_run=dict(rec['workflow_run'],head_sha='b'))):
            with self.assertRaisesRegex(ValueError,'OWNERSHIP'): verify_artifact(bad,*args)
        for x in ('', '0','12/3','-1','abc'):
            with self.assertRaises(ValueError): positive(x)

    def test_release_verified_before_delete(self):
        with patch('cleanup_artifact.find_release',return_value='exact') as find, patch('cleanup_artifact.run') as run:
            verify_and_delete('owner/repo','repos/owner/repo/actions/artifacts/123',{},'exact')
            find.assert_called_once(); run.assert_called_once_with(['gh','api','--method','DELETE','repos/owner/repo/actions/artifacts/123'],timeout=60)
        with patch('cleanup_artifact.find_release',return_value='wrong'), patch('cleanup_artifact.time.sleep'), patch('cleanup_artifact.run') as run:
            with self.assertRaisesRegex(ValueError,'DIGEST_MISMATCH'): verify_and_delete('owner/repo','endpoint',{},'exact')
            run.assert_not_called()

    def test_transient_metadata_retry(self):
        with patch('cleanup_artifact.find_release',side_effect=[None,'exact']), patch('cleanup_artifact.time.sleep') as sleep, patch('cleanup_artifact.run') as run:
            verify_and_delete('owner/repo','endpoint',{},'exact'); sleep.assert_called_once(); run.assert_called_once()

    def test_current_transfer_selection(self):
        env={'GITHUB_REPOSITORY':'owner/repo','ARTIFACT_ID':'123','ARTIFACT_RUN':'456','ARTIFACT_NAME':'native-transfer-456-1','DEFAULT_BRANCH':'main','GITHUB_SHA':'a','ARTIFACT_MODE':'build','GITHUB_RUN_ID':'456','GITHUB_RUN_ATTEMPT':'1'}
        with patch.dict(os.environ,env), patch('cleanup_artifact.gh_json',return_value=self.artifact()):
            self.assertEqual(selected(),('owner/repo','repos/owner/repo/actions/artifacts/123',123))
            with patch.dict(os.environ,{'ARTIFACT_RUN':'999'}):
                with self.assertRaisesRegex(ValueError,'TRANSFER_OWNERSHIP'): selected()

    def test_previous_artifact_selection(self):
        digest='a'*64; name='native-validated-'+digest[:16]
        env={'GITHUB_REPOSITORY':'owner/repo','ARTIFACT_ID':'123','ARTIFACT_RUN':'456','ARTIFACT_NAME':name,'DEFAULT_BRANCH':'main','GITHUB_SHA':'a','ARTIFACT_MODE':'reuse','EXPECTED_INPUT':digest}
        record=dict(self.artifact(),name=name)
        prior={'conclusion':'success','status':'completed','event':'workflow_dispatch','path':'.github/workflows/native.yml','head_repository':{'full_name':'owner/repo'},'head_branch':'main','head_sha':'a'}
        with patch.dict(os.environ,env), patch('cleanup_artifact.gh_json',side_effect=[prior,record]):
            self.assertEqual(selected()[2],123)
        with patch.dict(os.environ,env), patch('cleanup_artifact.gh_json',return_value=dict(prior,conclusion='failure')):
            with self.assertRaisesRegex(ValueError,'UNTRUSTED'): selected()

    def test_workflow_storage_policy(self):
        wf=(ROOT/'.github/workflows/native.yml').read_text(encoding='utf-8')
        self.assertEqual(wf.count('actions/upload-artifact@v6'),2)
        self.assertNotIn('native-evidence',wf); self.assertIn('retention-days: 3',wf)
        self.assertIn("publish_allowed == 'true' && steps.reuse.outputs.mode == 'build'",wf)
        self.assertIn("mode == 'build' && steps.reuse.outputs.publish_allowed != 'true'",wf)
        self.assertIn('artifact-ids: ${{ env.ARTIFACT_ID }}',wf)
        self.assertEqual(wf.count('actions: write'),1)
        self.assertGreater(wf.index('cleanup_artifact.py cleanup'),wf.index("dry-run: 'false'"))


if __name__=='__main__': unittest.main()
