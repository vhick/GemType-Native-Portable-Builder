"""Validate build outputs before any artifact upload."""
import os
from build import DIST, output
from publish_check import validate
from release_state import summary

def main():
    info,digest=validate(DIST,os.environ['EXPECTED_INPUT'])
    output('sha256',digest)
    output('transfer_name',f'native-transfer-{os.environ["GITHUB_RUN_ID"]}-{os.environ["GITHUB_RUN_ATTEMPT"]}')
    summary(f'### Validated Native package\n\n`{info["filename"]}`\n\nSHA256: `{digest}`\n\nReview ID: `{info["review_id"]}`\n\nElectron: {info["electron"]}; see docs/PRODUCTION.md for approval.')
if __name__=='__main__': main()
