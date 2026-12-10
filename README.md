# QuillRelay Native Builder b1r8 — Simplified Production

Independent modified build based on GemType by Ripon Chandra Malo (Matily), https://github.com/riponcm/GemType. Not endorsed by upstream. Windows x64; direct QuillRelay.exe startup, no launcher or installer. b1r4 is the user-confirmed working build/functionality baseline; filesystem containment was explicitly confirmed on b1r2. b1r6 successfully published a release; b1r7 corrected a release checksum parser but its latest workflow failed on a transient Windows directory rename. b1r8 removes manual approval and fixes smoke-test shutdown/relocation orchestration. The application storage and clipboard adapters are unchanged.

## GitHub Desktop (first run)
1. Install/sign into GitHub Desktop. File > New repository. Name: `GemType-Native-Portable-Builder`. Choose your local parent directory, leave README, Git ignore and License unset; the kit contains its files. Create repository.
2. Repository > Show in Explorer (`Ctrl+Shift+F`). Extract **all** kit files directly into the repository root, including `.github`, `.gitattributes` and `.gitignore`. Do not create an extra enclosing folder. Do not copy or overwrite `.git`.
3. Select all changes in GitHub Desktop. Commit to main, then Publish repository. Private is recommended initially; verify redistribution obligations before distributing publicly. No upstream fork or local build tool installation needed.
4. Open the repository in the browser; Actions > Native Windows build and publish > Run workflow. Select default branch (normally main).
5. To publish immediately, tick **Publish validated release** and leave **Force compilation** off. Click Run workflow. No preliminary test run, repository variable, secret, Review ID or manually entered checksum is required. Uncheck Publish for an optional test-only build.
6. Check the run Summary. For production, download the ZIP and SHA256SUMS.txt from Releases. For test-only, download the single `native-validated-<input ID>` artifact. Extract the inner ZIP to a writable directory and run `QuillRelay.exe`. See docs/USER-GUIDE.md and docs/ACCEPTANCE.md.

## Update an existing builder
Keep a backup of the old builder/release and Data. Extract b1r8 over the existing repository root, replace files, commit `b1r8 - Simplified production and Windows relocation fix`, push origin. Start a **new** workflow, not a re-run of an old commit. Existing `NATIVE_APPROVED_REVIEW` variables are ignored and may be deleted at Settings > Secrets and variables > Actions > Variables. No other changes to the repository are required. A fresh b1r8 build gets a new exact build identity and release tag; old releases remain untouched.

## Workflow options
| Option | Default | Behavior |
|---|---|---|
| Publish validated release | false | Tick to publish automatically after all automated checks; otherwise test-only. |
| Force compilation | false | Bypass reuse; never overwrite existing release. If an identical published release exists, a forced build is test-only. |

## Output and storage policy
- Test-only: one test artifact, 3 days, no release. An eligible same-input successful test can be reused instead of uploading another copy.
- Publish: automatically reuse the exact eligible validated test or compile and upload one temporary transfer (1-day retention). The isolated Windows publisher job has `contents: write` and `actions: write`; compilation has only read permissions. No PAT needed.
- Publisher dry-run then actual publish through the pinned universal action. Verify exact ZIP digest and checksum-file digest against the published managed release. Delete only the consumed artifact after verification. A deletion-only failure is a visible warning after release verification, and the artifact expires by its retention policy; a verification failure remains a hard error and preserves recovery data. This is not zero transient Actions storage.
- A verified identical release skips compilation/publication; no automatic release pruning or unrelated artifact deletion. Build identity includes the actual source commit, lock, runner/toolchain and builder files. Resolving inputs can still use runner time; changing inputs can yield a new release even with the same upstream version.

## Automatic safety checks (not a full security audit)
Exact upstream and dependency identities, source contract, license/privacy baseline, source adapters with fail-closed anchors, supported Electron patch and reviewed major ceiling 45, compatible electron-builder 26.x >=26.18.1, registry/integrity checks, upstream tests, actual Windows smoke tests, app-owned path checks, clipboard and renderer checks, settings persistence, physical folder rename, SUBST alias, ZIP and SHA256 validation. Known licensing/privacy documents are compared against upstream immutable commit `b61f4c1efed330c418479ad4928b8d421379315f` (v1.0.0); legal document changes require maintenance rather than a routine approval variable. This check is limited to matching tracked legal/privacy file names and contents, not a legal opinion. Source drift beyond supported adapters fails with a diagnostic. No runtime version beyond the reviewed ceiling is accepted automatically.

b1r8 checks remaining app executable paths during smoke shutdown and retries transient WinError 5/32/33 on relocation up to ten attempts. Permanent locks fail validation; unrelated processes are not terminated. The app itself and original b1r4 storage/clipboard logic are unchanged. Actual Windows execution of the revised test is pending.

Upstream still stores its API key in plaintext and enables Node integration in local renderers. Named host filesystem snapshots are not exhaustive registry or filesystem surveillance. Full API functionality and actual profile migrations are not automated. Manual acceptance is recommended, especially on new upstream/runtime changes; it is not an approval gate. Never share real Data or credentials. Unsigned binary. Keep old releases and backups; do not disable Windows security.

## Documents
- docs/PRODUCTION.md: publishing and storage behavior.
- docs/ACCEPTANCE.md: optional manual acceptance and CI checks.
- docs/TROUBLESHOOTING.md: actionable failure diagnostics.
- docs/USER-GUIDE.md: launch and safe updates.
- docs/SOURCE-AUDIT.md and docs/RUNTIME-MIGRATION.md: source and runtime design/history.

Local regression suite: 47 tests, including simulated Windows locks and release/cleanup logic. Linux tests do not establish Windows execution or actual remote publication for b1r8.
