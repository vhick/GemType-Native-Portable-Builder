"""Delete only the exact consumed artifact, after verifying the published release.
Run solely in the isolated publisher job, never during upstream execution.
"""
import os
import re
import subprocess
import time
from build import ROOT, run, read
from release_state import gh_json, find_release, trusted_run, summary


def positive(value):
    if not re.fullmatch(r'[1-9][0-9]*', str(value)):
        raise ValueError('INVALID_ARTIFACT_OR_RUN_ID')
    return int(value)


def verify_artifact(record, artifact_id, run_id, name, head, branch):
    wr = record.get('workflow_run') or {}
    if (record.get('id') != artifact_id or record.get('name') != name
            or record.get('expired') is not False or wr.get('id') != run_id
            or wr.get('head_sha') != head or wr.get('head_branch') != branch):
        raise ValueError('ARTIFACT_OWNERSHIP_MISMATCH')


def selected():
    repo = os.environ['GITHUB_REPOSITORY']
    aid = positive(os.environ['ARTIFACT_ID']); rid = positive(os.environ['ARTIFACT_RUN'])
    name = os.environ['ARTIFACT_NAME']; branch = os.environ['DEFAULT_BRANCH']
    head = os.environ['GITHUB_SHA']
    mode = os.environ['ARTIFACT_MODE']
    if mode == 'build':
        if rid != positive(os.environ['GITHUB_RUN_ID']) or name != f'native-transfer-{rid}-{positive(os.environ["GITHUB_RUN_ATTEMPT"])}':
            raise ValueError('TRANSFER_OWNERSHIP_MISMATCH')
    elif mode == 'reuse':
        expected = os.environ['EXPECTED_INPUT']
        if not re.fullmatch(r'[0-9a-f]{64}', expected) or name != 'native-validated-' + expected[:16]:
            raise ValueError('REUSED_ARTIFACT_NAME_MISMATCH')
        if not trusted_run(gh_json(f'repos/{repo}/actions/runs/{rid}'), repo, branch, head):
            raise ValueError('UNTRUSTED_ARTIFACT_RUN')
    else:
        raise ValueError('INVALID_HANDOFF_MODE')
    endpoint = f'repos/{repo}/actions/artifacts/{aid}'
    verify_artifact(gh_json(endpoint), aid, rid, name, head, branch)
    return repo, endpoint, aid


def verify_published(repo, plan, digest):
    # Release metadata/digests can be briefly delayed. Bounded retry; no deletion
    # unless the managed release has the exact accepted ZIP and checksum.
    for attempt in range(3):
        try:
            if find_release(repo, plan) != digest:
                raise ValueError('PUBLISHED_RELEASE_DIGEST_MISMATCH')
            break
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError):
            if attempt == 2:
                raise
            time.sleep(5 * (attempt + 1))


def delete_verified_artifact(endpoint):
    # Publication is already verified. A failed deletion must not make a
    # valid release look like a failed publish; retain the short-lived artifact.
    # Retry transient errors and handle an already-deleted artifact idempotently.
    for attempt in range(3):
        try:
            run(['gh', 'api', '--method', 'DELETE', endpoint], timeout=60)
            return True
        except (OSError, subprocess.SubprocessError) as e:
            try:
                check=subprocess.run(['gh','api',endpoint],capture_output=True,text=True,
                                     encoding='utf-8',errors='replace',timeout=60)
                if check.returncode and re.search(r'HTTP 404\b',check.stderr,re.I):
                    return True
            except (OSError, subprocess.SubprocessError):
                pass
            if attempt < 2:
                time.sleep(2**attempt)
            else:
                summary(f'::warning::Release verified; artifact cleanup could not complete ({type(e).__name__}). Artifact expires by its retention policy; delete manually if needed.')
                return False


def verify_and_delete(repo, endpoint, plan, digest):
    verify_published(repo, plan, digest)
    return delete_verified_artifact(endpoint)


def main():
    import sys
    if sys.argv[1] == 'preflight':
        repo, endpoint, aid = selected()
        summary(f'Verified artifact handoff ID {aid}.')
    elif sys.argv[1] == 'cleanup':
        # Only a trusted script-generated receipt from publish_check, never an
        # artifact-provided executable or script, is consumed here.
        receipt = read(ROOT / 'publish-receipt.json')
        if receipt['tag'] != os.environ['EXPECTED_TAG'] or receipt['digest'] != os.environ['EXPECTED_SHA']:
            raise ValueError('PUBLISH_RECEIPT_MISMATCH')
        # Verify publication first. If the separate cleanup ownership check
        # fails, do not delete anything and do not misreport the verified release.
        verify_published(os.environ['GITHUB_REPOSITORY'],receipt,receipt['digest'])
        try:
            repo, endpoint, aid = selected()
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as e:
            summary(f'::warning::Published release `{receipt["tag"]}` verified; artifact cleanup ownership check unavailable or failed ({type(e).__name__}). No deletion attempted. Artifact expires automatically.')
            return
        deleted=delete_verified_artifact(endpoint)
        summary(f'Published release `{receipt["tag"]}` verified. Consumed Actions artifact {aid} '+('deleted.' if deleted else 'not deleted; see cleanup warning.'))
    else:
        raise ValueError('UNKNOWN_CLEANUP_MODE')


if __name__ == '__main__':
    main()
