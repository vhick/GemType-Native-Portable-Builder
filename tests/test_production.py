import hashlib, json, os, sys, tempfile, unittest, zipfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT/'scripts'))
from build import CFG, fingerprint, review_identity, dependency_review, sha
from publish_check import validate, check_identity, REQUIRED
from release_state import verify_release, trusted_run, MARKER

def fixture():
    base={'repository':CFG['upstream'],'revision':CFG['revision'],'publisher_commit':CFG['publisher_commit'],'builder_repository':'owner/repo','commit':'a'*40,'release_tag':'v1.0.0','source_contract':{'policy':'native-source-contract-v1','files':{'desktop/main.js':{'sha256':'abc','mode':'100644'}}},'desktop_version':'0.1.5','electron':'45.7.0','electron_builder':'26.18.1','node':'v22.1.0','npm':'10.1.0','builder_files':{'scripts/portable-init.js':'abc'},'dependency_review':{'node_modules/electron':'45'},'lock_sha256':'b'*64,'runner_image':'x'}
    full=fingerprint(base); base.update(input_sha256=full,input_id=full[:16],review_id=review_identity(base),tag=f'portable-v0.1.5-{CFG["revision"]}-native-{full}',filename=f'QuillRelay-0.1.5-{CFG["revision"]}-native-x64-{full[:16]}.zip',runtime_supported=True,validation={k:True for k in ('windows_smoke','upstream_unit_tests','path_relocation','host_named_path_snapshot','clipboard_roundtrip','renderer_ipc')}); return base

class ProductionTests(unittest.TestCase):
    def test_review_boundaries(self):
        b=fixture(); key=b['review_id']; self.assertEqual(review_identity(dict(b,electron='45.8.0',lock_sha256='changed',node='v22.9.0')),key)
        self.assertEqual(review_identity(dict(b,commit='c'*40,desktop_version='0.2.0',release_tag='v1.1.0')),key)
        for change in ({'source_contract':{'files':{'new':'changed'}}},{'desktop_version':'1.0.0'},{'release_tag':'v2.0.0'},{'electron':'46.1.0'},{'builder_files':{'a':'changed'}},{'node':'v24.0.0'},{'dependency_review':{'new':'1'}}): self.assertNotEqual(review_identity(dict(b,**change)),key)
    def test_dependency_major_review(self):
        self.assertEqual({k:v['family'] for k,v in dependency_review({'packages':{'':{},'a':{'version':'1.2.3'},'b':{'version':'0.4.5'}}}).items()},{'a':'1','b':'0.4'})
        with self.assertRaises(ValueError): dependency_review({'packages':{'a':{'version':'git'}}})
    def test_full_identity_and_tamper(self):
        b=fixture(); check_identity(b)
        with self.assertRaisesRegex(ValueError,'IDENTITY'): check_identity(dict(b,lock_sha256='tampered'))
        with self.assertRaisesRegex(ValueError,'INVALID_TAG'): check_identity(dict(b,tag='other'))
    def test_release_checks(self):
        b=fixture(); sums=f'{"c"*64} {b["filename"]}\n'.encode(); record={'tag_name':b['tag'],'body':MARKER,'draft':False,'prerelease':False,'assets':[{'name':b['filename'],'digest':'sha256:'+'c'*64,'size':100,'state':'uploaded'},{'name':'SHA256SUMS.txt','digest':'sha256:'+hashlib.sha256(sums).hexdigest(),'size':len(sums),'state':'uploaded'}]}
        self.assertEqual(verify_release(record,b,sums),'c'*64)
        for change in ({'draft':True},{'body':'manual'},{'assets':record['assets'][:1]},{'assets':[dict(record['assets'][0],digest=None),record['assets'][1]]}):
            with self.assertRaises(ValueError): verify_release(dict(record,**change),b,sums)
        with self.assertRaises(ValueError): verify_release(record,b,sums.replace(b'c',b'd',1))
    def test_trusted_run(self):
        r={'conclusion':'success','status':'completed','event':'workflow_dispatch','path':'.github/workflows/native.yml','head_repository':{'full_name':'owner/repo'},'head_branch':'main','head_sha':'x'}
        self.assertTrue(trusted_run(r,'owner/repo','main','x'))
        for change in ({'conclusion':'failure'},{'head_sha':'y'},{'head_branch':'other'},{'head_repository':{'full_name':'other/repo'}},{'event':'pull_request'}): self.assertFalse(trusted_run(dict(r,**change),'owner/repo','main','x'))
    def test_package_gate(self):
        b=fixture(); smoke=[{'ok':True,'clipboard_roundtrip':True,'renderer_ipc':True,'electron':b['electron']}]*4
        with tempfile.TemporaryDirectory() as t, patch.dict(os.environ,{'GITHUB_REPOSITORY':'owner/repo'}), patch('publish_check.builder_files',return_value=b['builder_files']), patch('publish_check.latest_electron',return_value={'45':b['electron']}):
            d=Path(t); p=d/b['filename']
            def make(extra=None):
                with zipfile.ZipFile(p,'w') as z:
                    for f in REQUIRED: z.writestr(f,json.dumps(b if f=='BUILD-INFO.json' else smoke) if f in ('BUILD-INFO.json','WINDOWS-SMOKE.json') else 'fixture')
                    if extra: z.writestr(extra,'bad')
                (d/'SHA256SUMS.txt').write_bytes(f'{sha(p)}  {p.name}\n'.encode()); return sha(p)
            digest=make(); self.assertEqual(validate(d,b['input_sha256'],digest,b['review_id'])[1],digest)
            for args in [(b['input_sha256'],'0'*64,b['review_id']),(b['input_sha256'],digest,'wrong'),('0'*64,digest,b['review_id'])]:
                with self.assertRaises(ValueError): validate(d,*args)
            with patch('publish_check.latest_electron',return_value={'45':'45.8.0'}):
                with self.assertRaisesRegex(ValueError,'OUTDATED'): validate(d,b['input_sha256'])
            for extra in ['Data/secret','../escape','quillrelay.EXE']:
                make(extra)
                with self.assertRaises(ValueError): validate(d,b['input_sha256'])
    def test_decision_matrix(self):
        from release_state import main
        plan=fixture(); review=plan['review_id']
        cases=[(False,False,None,False,'','build','false'),(True,False,None,False,'','build','false'),(True,False,None,True,review,'reuse','true'),(True,False,'digest',False,review,'skip','false'),(True,True,'digest',True,review,'build','false'),(True,True,None,True,review,'build','true'),(True,False,None,False,review,'build','true')]
        for publish,force,existing,reused,approval,mode,allowed in cases:
            env={'GITHUB_REPOSITORY':'owner/repo','GITHUB_REF_NAME':'main','DEFAULT_BRANCH':'main','WANT_PUBLISH':str(publish).lower(),'FORCE_REBUILD':str(force).lower(),'APPROVED_REVIEW':approval}
            with self.subTest(publish=publish,force=force,existing=existing,reused=reused,approved=bool(approval)), patch.dict(os.environ,env), patch('release_state.read',return_value=plan), patch('release_state.find_release',return_value=existing), patch('release_state.reuse_test',return_value=(123,456) if reused else False) as reuse, patch('release_state.summary'), patch('release_state.output') as out:
                main(); expected={'mode':mode,'publish_allowed':allowed}
                if mode=='reuse': expected.update(reused_id=123,reused_run=456)
                self.assertEqual(dict(c.args for c in out.call_args_list),expected)
                if force or existing: reuse.assert_not_called()
    def test_workflow_controls_and_permissions(self):
        wf=(ROOT/'.github/workflows/native.yml').read_text(encoding='utf-8'); self.assertIn('force_rebuild:',wf); self.assertIn('publish:',wf); self.assertNotIn('test_run_id:',wf); self.assertNotIn('approved_sha256:',wf); self.assertIn('contents: write',wf); self.assertIn('needs: build',wf); self.assertIn('retention-days: 1',wf); self.assertEqual(wf.count("prune: 'false'"),2)
if __name__=='__main__': unittest.main()
