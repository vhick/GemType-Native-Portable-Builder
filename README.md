# QuillRelay — Native Windows builder (GemType-derived), b1r7

Independent modified build based on GemType by Ripon Chandra Malo (Matily), https://github.com/riponcm/GemType. Not endorsed by upstream. Windows x64, actual application EXE, no launcher or installer. b1r4 is the December 10, 2026 user-confirmed working build/functionality baseline; host filesystem containment was explicitly confirmed on b1r2. b1r6 is based on the b1r5 consolidated kit. It changes source approval and artifact/release orchestration, not the application storage or clipboard adapters. Local synthetic tests are not live Windows/publishing verification.

## Update your existing GitHub Desktop repository
1. Back up the working builder and application, including Data. Extract this consolidated kit.
2. Open the existing GemType-Native-Portable-Builder repository in GitHub Desktop. Press Ctrl+Shift+F. Copy all extracted files directly into the repository root, replacing existing files. Keep `.git` intact. Include `.gitattributes` and `.github/workflows/native.yml`.
3. Commit with summary `b1r7 - Release checksum compatibility fix`. Click **Push origin**. Check that `config.json` says `b1r7` on GitHub.
4. Open Actions > Native Windows build and publish > Run workflow. Select the default branch; leave both `publish` and `force_rebuild` unchecked. Start a new run, not a rerun of an old revision.
5. Download `native-validated-<build ID>` (or follow the existing artifact link in Summary if reused). The only artifact contains the Native ZIP and SHA256SUMS.txt. No separate evidence artifact: BUILD-INFO.json, WINDOWS-SMOKE.json and corresponding source/lockfile are inside the application ZIP. Extract in a new writable folder, launch `QuillRelay.exe` directly. Complete docs/ACCEPTANCE.md, including b1r4 Data migration, host containment and real functionality tests.
6. Copy the **Review ID** from the successful run Summary, not the Build identity or ZIP digest. In Settings > Secrets and variables > Actions > Variables, create or edit repository variable `NATIVE_APPROVED_REVIEW` using that value. Save. A b1r6 approval is not valid for b1r7 because the builder fingerprint changed. This variable is not a secret or credential.
7. Start another fresh workflow with `publish` checked, `force_rebuild` unchecked. A compatible, exact existing test artifact is downloaded directly by the publisher (no new transfer upload). If absent, a fresh validated package is transferred through a one-day temporary artifact. After release verification, the consumed artifact is deleted automatically. Confirm the ZIP and SHA256SUMS.txt in Releases. See docs/PRODUCTION.md.

## First-time GitHub Desktop setup
File > New repository; name GemType-Native-Portable-Builder; choose your preferred parent directory; leave generated README, gitignore and license options off. Create repository, open folder with Ctrl+Shift+F, and extract this kit into its root. Commit and Publish repository (private recommended). No fork, PAT or local compiler required. Continue from step 4 above. If Actions are disabled, enable them subject to repository/organization policy. Build job is read-only; publisher explicitly requests contents: write and actions: write for exact-artifact cleanup. No global write-permission change needed.

## Workflow options
| Input | Default | Behavior |
|---|---|---|
| publish | false | Test only unless explicitly enabled and compatibility approval matches |
| force_rebuild | false | Compile instead of reuse; never overwrite existing release |

- Test or review-required build: one validated artifact, three-day retention; no separate diagnostics artifact. Existing eligible test output is reused without another upload.
- Approved production: exact previous test artifact reused directly, or a one-day transfer artifact for a fresh build. Delete the consumed artifact after verifying the release. No retained duplicate on successful cleanup.
- Identical verified release: skip without new upload unless force is selected. Force with an existing release is intentionally test-only.
- Build/security/portability failure: no package artifact. Logs/Summary are diagnostic evidence.
- Publishing or cleanup failure: recovery artifact may remain until expiry; inspect Summary and the release before retrying. Never delete unrelated artifacts or releases. No automatic release pruning or visibility change.

## Smart compatibility approval
The exact Build identity still includes upstream commit, version, lock, runner/toolchain and builder files. A new source commit alone no longer changes the Review ID. Instead, the compatibility contract covers pristine tracked paths, file contents and modes, manifest settings except the exact desktop version, both desktop and release major versions, license/notice/trademark files, dependency families/topology/source/metadata, runtime/toolchain majors and builder files. Explicit root README.md, CHANGELOG.md, CHANGES.md and RELEASE_NOTES.md and the raw npm lock are excluded from the source contract; lock compatibility and exact checksum are evaluated separately. Compatible version-only/documentation releases and lock updates within the approved boundary can reuse approval; **actual JavaScript/HTML, asset, test, manifest settings, or other unclassified source changes still require review**. No classifier can prove arbitrary changed code safe. A version number by itself never authorizes publication. Compare BUILD-INFO.json's source_contract and dependency_review to the accepted copy for diagnostics. See docs/PRODUCTION.md.

## Compatibility and maintenance
The b1r4 portable-init.js, adapt.py, runtime_policy.py, self-test.js and icons remain byte-identical. Supported Electron patches are resolved dynamically within reviewed major ceiling 45; electron-builder 26.x >=26.18.1; Node follows upstream declarations with Node 22 fallback. Major versions outside the reviewed ceiling fail for maintenance. UTF-8 and LF/CRLF protections remain. Keep old releases and Data backups. Never assume profile downgrade compatibility. Do not share configured Data or keys. Upstream plaintext API-key storage and renderer Node integration remain security limitations; supported Electron does not constitute a full security audit. Unsigned binaries; never disable security protections.

## Files and tests
- `scripts/build.py`: source, lock, identity, compile, Windows smoke, ZIP and provenance.
- `scripts/source_review.py`: pristine source compatibility contract.
- `scripts/release_state.py`: release collision checks, exact test reuse and publication decision.
- `scripts/publish_check.py`, `scripts/verify_output.py`: package, identity, runtime support and review gates.
- `scripts/cleanup_artifact.py`: exact handoff ownership and verified release cleanup.
- `scripts/adapt.py`, `scripts/runtime_policy.py`, `scripts/portable-init.js`, `scripts/self-test.js`: preserved runtime implementation.
- `docs/PRODUCTION.md`, `docs/ACCEPTANCE.md`, `docs/TROUBLESHOOTING.md`: maintenance and setup.
- Local synthetic tests: `python -X warn_default_encoding -W error::EncodingWarning -m unittest discover -s tests -v`.

## b1r7 checksum compatibility fix

The b1r6 production run 48502032994 successfully published its release, but the final verification rejected the downloaded checksum file format. The log does not show the actual file bytes. The pinned publisher source explicitly writes one space and LF; CRLF, extra whitespace or another conventional variant is possible but unconfirmed. b1r7 accepts conventional single-entry SHA-256 formats while still requiring exact filename, original checksum asset size and digest, package digest, release ownership and the accepted package digest before cleanup. Unexpected content is reported using a bounded escaped byte preview. See docs/TROUBLESHOOTING.md for recovering the already published b1r6 release without another build. Local regression suite: 39 tests; live b1r7 cleanup remains unverified.
