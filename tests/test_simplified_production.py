import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from build import CFG
from windows_wait import relocate_directory, wait_for_application_exit
from source_review import verify_legal_baseline
from release_state import find_release, MARKER
from cleanup_artifact import verify_and_delete
from test_production import fixture


def winerror(code):
    e=PermissionError('simulated Windows sharing error')
    e.winerror=code
    return e


class SimplifiedProductionTests(unittest.TestCase):
    def test_transient_relocation(self):
        with tempfile.TemporaryDirectory() as t, patch('windows_wait.time.sleep') as sleep:
            a=Path(t)/'smoke first'; b=Path(t)/'smoke relocated'; a.mkdir(); (a/'profile').write_bytes(b'settings')
            original=Path.rename; calls=[]
            def rename(path,dest):
                calls.append(path)
                if len(calls)<=2: raise winerror(5 if len(calls)==1 else 32)
                return original(path,dest)
            with patch.object(Path,'rename',rename): relocate_directory(a,b)
            self.assertEqual(len(calls),3); self.assertEqual(sleep.call_count,2)
            self.assertFalse(a.exists()); self.assertEqual((b/'profile').read_bytes(),b'settings')

    def test_permanent_lock_fails_and_preserves_source(self):
        with tempfile.TemporaryDirectory() as t, patch('windows_wait.time.sleep'), patch.object(Path,'rename',side_effect=winerror(33)) as rename:
            a=Path(t)/'first'; b=Path(t)/'second'; a.mkdir()
            with self.assertRaisesRegex(RuntimeError,'SMOKE_RELOCATION_LOCKED'): relocate_directory(a,b,attempts=3)
            self.assertEqual(rename.call_count,3); self.assertTrue(a.is_dir()); self.assertFalse(b.exists())

    def test_no_retry_for_other_errors_or_existing_destination(self):
        with tempfile.TemporaryDirectory() as t, patch('windows_wait.time.sleep') as sleep:
            a=Path(t)/'first'; b=Path(t)/'second'; a.mkdir()
            with patch.object(Path,'rename',side_effect=winerror(3)) as rename:
                with self.assertRaises(PermissionError): relocate_directory(a,b)
                rename.assert_called_once()
            b.mkdir()
            with patch.object(Path,'rename') as rename:
                with self.assertRaises(FileExistsError): relocate_directory(a,b)
                rename.assert_not_called()
            sleep.assert_not_called()

    def test_child_exit_wait(self):
        with patch('windows_wait.app_processes',side_effect=[[123],[124],[]]) as query, patch('windows_wait.time.sleep') as sleep:
            wait_for_application_exit(Path('test'),'QuillRelay.exe')
            self.assertEqual(query.call_count,3); self.assertEqual(sleep.call_count,2)
        with patch('windows_wait.app_processes',return_value=[123]), patch('windows_wait.time.sleep'):
            with self.assertRaisesRegex(RuntimeError,'SMOKE_CHILD_PROCESS_STILL_RUNNING'): wait_for_application_exit(Path('test'),'QuillRelay.exe',2)

    def test_legal_baseline_unchanged_and_changed(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)
            def git(*args):
                return subprocess.run(['git',*args],cwd=root,check=True,capture_output=True,text=True,encoding='utf-8',timeout=20).stdout.strip()
            git('init','-q'); git('config','user.name','Test'); git('config','user.email','test@example.invalid')
            for n in ('LICENSE','NOTICE','TRADEMARK.md','PRIVACY.md','main.js'):
                (root/n).write_text(n,encoding='utf-8')
            git('add','.'); git('commit','-qm','baseline'); baseline=git('rev-parse','HEAD')
            (root/'main.js').write_text('ordinary code update',encoding='utf-8'); git('add','.'); git('commit','-qm','code'); update=git('rev-parse','HEAD')
            self.assertEqual(verify_legal_baseline(root,baseline,update)['commit'],baseline)
            (root/'NOTICE').write_text('new terms',encoding='utf-8'); git('add','.'); git('commit','-qm','terms')
            with self.assertRaisesRegex(ValueError,'LICENSE_OR_PRIVACY_REVIEW_REQUIRED.*NOTICE'): verify_legal_baseline(root,baseline,git('rev-parse','HEAD'))
            self.assertRegex(CFG['license_baseline_commit'],r'^[0-9a-f]{40}$')

    def test_release_metadata_fast_path(self):
        plan=fixture(); digest='a'*64; sums=f'{digest}  {plan["filename"]}\n'.encode('utf-8')
        record={'tag_name':plan['tag'],'body':MARKER,'draft':False,'prerelease':False,'assets':[{'name':plan['filename'],'digest':'sha256:'+digest,'size':100,'state':'uploaded'},{'name':'SHA256SUMS.txt','digest':'sha256:'+hashlib.sha256(sums).hexdigest(),'size':len(sums),'state':'uploaded'}]}
        with patch('release_state.pages',return_value=[[record]]), patch('release_state.run') as run:
            self.assertEqual(find_release('owner/repo',plan),digest); run.assert_not_called()
            with self.assertRaisesRegex(ValueError,'RELEASE_ASSET_DIGEST'):
                record['assets'][0]['state']='new'; find_release('owner/repo',plan)
            run.assert_not_called()

    def test_cleanup_failure_is_warning_after_verified_publication(self):
        with patch('cleanup_artifact.find_release',return_value='exact'), patch('cleanup_artifact.run',side_effect=subprocess.CalledProcessError(1,['gh'])) as run, patch('cleanup_artifact.subprocess.run',return_value=Mock(returncode=1,stderr='HTTP 403')), patch('cleanup_artifact.time.sleep'), patch('cleanup_artifact.summary') as summary:
            self.assertFalse(verify_and_delete('owner/repo','endpoint',{},'exact'))
            self.assertEqual(run.call_count,3); self.assertIn('::warning::',summary.call_args.args[0])
        with patch('cleanup_artifact.find_release',return_value='exact'), patch('cleanup_artifact.run',side_effect=subprocess.CalledProcessError(1,['gh'])), patch('cleanup_artifact.subprocess.run',return_value=Mock(returncode=1,stderr='HTTP 404')):
            self.assertTrue(verify_and_delete('owner/repo','endpoint',{},'exact'))

    def test_publish_without_repository_variables(self):
        from release_state import main
        with patch.dict(os.environ,{'GITHUB_REPOSITORY':'owner/repo','GITHUB_REF_NAME':'main','DEFAULT_BRANCH':'main','WANT_PUBLISH':'true','FORCE_REBUILD':'false'},clear=True), patch('release_state.read',return_value=fixture()), patch('release_state.find_release',return_value=None), patch('release_state.reuse_test',return_value=False), patch('release_state.summary'), patch('release_state.output') as out:
            main(); self.assertEqual(dict(c.args for c in out.call_args_list),{'mode':'build','publish_allowed':'true'})

    def test_post_publish_ownership_failure_warns_only_after_verification(self):
        from cleanup_artifact import main
        env={'GITHUB_REPOSITORY':'owner/repo','EXPECTED_TAG':'tag','EXPECTED_SHA':'exact'}
        receipt={'tag':'tag','digest':'exact','filename':'native.zip'}
        with patch.dict(os.environ,env,clear=True), patch('sys.argv',['cleanup_artifact.py','cleanup']), patch('cleanup_artifact.read',return_value=receipt), patch('cleanup_artifact.verify_published') as verify, patch('cleanup_artifact.selected',side_effect=ValueError('ownership')), patch('cleanup_artifact.delete_verified_artifact') as delete, patch('cleanup_artifact.summary') as summary:
            main(); verify.assert_called_once_with('owner/repo',receipt,'exact'); delete.assert_not_called(); self.assertIn('::warning::',summary.call_args.args[0])
        with patch.dict(os.environ,env,clear=True), patch('sys.argv',['cleanup_artifact.py','cleanup']), patch('cleanup_artifact.read',return_value=receipt), patch('cleanup_artifact.verify_published',side_effect=ValueError('digest mismatch')), patch('cleanup_artifact.selected') as select:
            with self.assertRaisesRegex(ValueError,'digest mismatch'): main()
            select.assert_not_called()
