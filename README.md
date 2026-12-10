# QuillRelay — Native Windows builder (GemType-derived), b1r5

Independent modified build based on GemType by Ripon Chandra Malo (Matily), https://github.com/riponcm/GemType. Not endorsed by upstream. Windows x64, actual application EXE, no launcher or installer. b1r4 is the December 10, 2026 user-confirmed working build/functionality baseline; host filesystem containment was explicitly confirmed on b1r2. b1r5 changes build orchestration and publication only. Windows b1r5 CI and live publication have not yet been tested.

## Update your existing GitHub Desktop repository
1. Back up b1r4 builder and working application (including Data). Download and extract this consolidated b1r5 kit.
2. Open the existing GemType-Native-Portable-Builder repository in GitHub Desktop. Press Ctrl+Shift+F to open its local folder. Copy all kit files directly into this folder, replacing existing files. Keep `.git` intact. Verify `.gitattributes` and `.github/workflows/native.yml` are included.
3. Commit all changes with summary `b1r5 - Production automation and safe release reuse`. Click **Push origin**. Confirm `config.json` says b1r5 on GitHub.
4. Open Actions > Native Windows build and publish > Run workflow. Select the default branch; leave both `publish` and `force_rebuild` off. Start a new workflow, not a rerun of b1r4.
5. Download `native-validated-<build ID>` and `native-evidence` after successful validation. The artifact contains a separate native ZIP plus SHA256SUMS.txt. Extract the inner ZIP in a new writable folder. Start `QuillRelay.exe` directly. See docs/ACCEPTANCE.md and docs/USER-GUIDE.md.
6. Complete the manual review, including b1r4 Data migration and supported Electron checks. In the successful run Summary, copy the **Review ID** (not the ZIP SHA256 or Build identity). In repository Settings > Secrets and variables > Actions > Variables, choose New repository variable. Name `NATIVE_APPROVED_REVIEW`; value = that exact Review ID. Save. This is a repository variable, not a secret, and is not a credential.
7. Start a fresh workflow with `publish` checked, `force_rebuild` unchecked. If matching validated test output still exists it is reused automatically. Otherwise the workflow resolves and builds current compatible inputs and revalidates them; publication is allowed only for the approved review boundary. Open Releases to confirm the ZIP and checksum appear. See docs/PRODUCTION.md for details and limitations.

## First-time GitHub Desktop setup
Use File > New repository, name GemType-Native-Portable-Builder, select your preferred parent directory, and leave generated README, gitignore and license options off. Create repository, open local folder with Ctrl+Shift+F, and extract this kit into its root. Commit all files and Publish repository (private recommended). No fork, PAT, or local compiler required. Continue from step 4 above. If Actions are disabled, enable them subject to repository/organization policy. The publisher job has explicit contents: write; the build job is read-only. No need to give all workflows write access.

## Workflow controls
| Input | Default | Behavior |
|---|---|---|
| publish | false | Test only unless explicitly enabled and review ID matches |
| force_rebuild | false | Ignore reusable test packages and compile; never overwrite a verified existing release |

If publish is on but approval is missing or different, a validated test artifact is produced instead; the run summary explains why no release was published. Existing verified release is skipped unless force is on; a forced rebuild of an existing release is test-only. Test artifacts expire after seven days. Publishing uses a one-day transfer artifact to isolate the write token from source/dependency execution. No automatic pruning. Repository visibility is unchanged.

## Compatibility and maintenance
The b1r4 portable-init.js, adapt.py, runtime_policy.py, self-test.js and icons are preserved byte-for-byte. Electron resolution uses the official three stable major lines, selects the latest patch within reviewed compatibility (maximum major 45), and aligns electron-builder 26.x >=26.18.1. Lock reconciliation and engine-strict checks remain in place. Node derives from upstream declarations with Node 22 fallback. New major lines outside the reviewed ceiling fail for maintenance, not silent downgrade. UTF-8 and LF/CRLF protections remain. See docs/RUNTIME-MIGRATION.md and docs/SOURCE-AUDIT.md.

Exact input fingerprints cover source commit, declared/resolved toolchain, npm lock, runner image, builder files, publisher identity and dependency compatibility. A separate review fingerprint requires renewed acceptance for any upstream commit, builder file, dependency topology/major (minor for 0.x), Electron/packager/Node/npm major change. Some dependency patch releases can introduce new dependencies and therefore trigger review. It is intentionally conservative. Same review boundary does not promise byte-identical binaries; fresh compatible builds still run mandatory tests. Use the exact prior artifact when available. Runner and registry changes can alter the exact input fingerprint, so duplicate skipping is conditional.

Keep successful release ZIPs and the corresponding source/lock records. To roll back, use the previous application's original Data backup; never assume backward profile compatibility. Do not share API keys or configured Data. Supported Electron is not a full security audit: upstream uses plaintext API key storage and renderer Node integration. Review security and licensing before approval. Unsigned binaries; do not disable security protections.

## Files and local checks
- `scripts/build.py`: stable source resolution, exact lock preparation, Native compile and smoke tests, ZIP and provenance.
- `scripts/release_state.py`: read-only release collision/digest checks and prior test reuse.
- `scripts/publish_check.py`, `scripts/verify_output.py`: exact package, identity, support and review gates.
- `scripts/adapt.py`, `scripts/runtime_policy.py`, `scripts/portable-init.js`, `scripts/self-test.js`: preserved b1r4 runtime implementation.
- `docs/PRODUCTION.md`: initial review, routine runs, limitations and acceptance.
- `tests/`: offline synthetic tests. Run `python -X warn_default_encoding -W error::EncodingWarning -m unittest discover -s tests -v`.
