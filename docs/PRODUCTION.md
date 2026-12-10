# Production publishing (b1r8)

No Review ID, no repository configuration variable, no preliminary test required, no secret/PAT. `Publish validated release` is the only publishing decision. Start a fresh workflow from the default branch; do not re-run older commits. `Force compilation` bypasses reuse but never overwrites an existing release. Test-only is the default. The builder never changes repository visibility.

## One-run production
1. Update and push the builder via GitHub Desktop.
2. Actions > Native Windows build and publish > Run workflow. Tick Publish validated release; leave Force compilation unchecked.
3. The read-only build job resolves source, lock, runtime and build fingerprint, checks the audited legal baseline, checks for existing validated release/test output, builds if necessary and runs mandatory automated Windows tests. A valid existing release skips publication; an existing eligible test artifact may be used directly.
4. The isolated publisher job checks exact artifact ownership, downloads only the selected artifact, verifies ZIP, provenance, Windows evidence and runtime support again, and checks for collisions. It calls the pinned universal Release Publisher twice (dry-run and actual). The publisher generates the release checksum and checks the draft before publishing.
5. After publishing, verify managed release tag and exact asset set, package SHA-256 and checksum-file SHA-256. The normal path reconstructs the publisher's exact two-space/LF checksum bytes from GitHub's package asset digest and verifies against the checksum asset's reported size/digest. Fallback downloads the checksum file and verifies raw bytes and standard checksum format. Verification must match the accepted ZIP before deletion.
6. Delete only the consumed Actions artifact. A transient deletion error retries; an already-deleted artifact is accepted on confirmed 404 after a failed deletion. If only deletion fails, the run warns and the artifact expires automatically (1 day for transfer, 3 days for test). Verification failure is a hard error and no deletion occurs. Check release and run summary before rebuilding.

## Output matrix
| Condition | Retained result |
|---|---|
| Publish off | One test artifact, 3 days; eligible existing test reused |
| Publish on, fresh validated build | Release; one temporary transfer, deleted after verification |
| Publish on, exact eligible previous test | Release; previous test consumed/deleted, no new transfer |
| Existing verified exact release | No new output or compile unless Force |
| Force and exact existing release | Test artifact only; no overwrite |
| Failed validation | No new package published |
| Publisher or verification failure | Recovery artifact retained until expiry; draft/release may exist |
| Verified release but cleanup failure | Release plus short-lived artifact, explicit warning |

Historical artifacts and releases are not automatically deleted. No separate evidence upload; validation/source records inside the ZIP and diagnostics in logs/Summary. Storage used briefly by isolated handoff still counts toward GitHub Actions usage while retained. See GitHub docs on artifact storage and REST deletion: https://docs.github.com/en/rest/actions/artifacts and https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax.

## Safety boundaries
The exact build fingerprint is independent of manual approvals (removed). Source contract and dependency family/source/metadata records remain evidence, not per-version approval gates. Source adapter and runtime checks still reject unsupported changes. Legal/privacy documents are compared with the immutable v1.0.0 source commit identified in config.json. If upstream changes licensing or privacy terms, stop and review before updating the baseline. Electron major versions outside the reviewed ceiling and failed source/runtime checks require maintenance. A version number alone is not proof of compatibility. New code can contain issues not detected by automation; review significant changes and test with disposable data. See ACCEPTANCE.md.

Shared action: vhick/portable-release-publisher v1.1.1, immutable commit cb64f86ac2d8c67506db5832de07f9ff58cbeaeb. Inputs files, tag, release-title, tag-prefix, keep-releases=3, prune=false, dry-run. No additional publisher or unsupported action inputs. GitHub Free-compatible standard runners. No retention pruning enabled.
