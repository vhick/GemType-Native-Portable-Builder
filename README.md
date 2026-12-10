# QuillRelay — Native Windows builder (GemType-derived), b1r4

Independent modified build based on GemType by Ripon Chandra Malo (Matily), https://github.com/riponcm/GemType. Not official or endorsed. Windows x64 only; no installer or launcher. b1r2 passed Windows CI and user-reported host file/folder containment on December 10, 2026. b1r3 is a candidate runtime migration, not yet Windows-tested. Production publishing requires a supported, fully patched runtime and acceptance of the exact ZIP. Do not use EOL builds with real credentials or sensitive text.

## b1r4 — Git line-ending fix

The Windows b1r3 run passed 12/13 local regression checks but failed the native storage checksum test because Git converted LF to CRLF. The exact reported hash was reproduced. The b1r2 storage script remains byte-for-byte unchanged in this ZIP. The regression test hashes LF-normalized bytes and still rejects other modifications; repository `.gitattributes` keeps text checkouts consistent. Actual package checksums remain raw SHA-256. Commit the new `.gitattributes` with all updated files and start a fresh run. No runtime or publishing behavior is changed. Windows b1r4 build remains pending.

## b1r3 — Adaptive Electron and clipboard compatibility
- The official Electron release feed determines the latest stable patch in each of the three supported major lines. npm interprets upstream semver; retain a supported upstream range if possible, otherwise select the newest reviewed supported major (review ceiling 45). A missing registry publication or no reviewed supported version stops the build; no silent fallback to EOL.
- Resolve electron-builder 26.x >=26.18.1 (Windows Electron 45 WER helper fix); avoid v27 breaking changes. Exact selected versions and reconciled lockfile are saved, engine-strict enforces actual Node compatibility. The existing manifest-driven Node selection and Node 22 fallback are retained. No forced engine bypass.
- Adapt the audited clipboard calls to await both old and new Electron API results. Reject changed source anchors; test real clipboard roundtrip, clear, renderer IPC and previous Native storage/relocation checks. Electron 42+ changed binary acquisition; the packager acquires the distribution. No external app launcher.
- Updated artifact actions to upload v6 / download v7 (Node 24 action runtimes). Publisher pin unchanged. Manual exact-artifact approval remains mandatory until the new runtime is tested on Windows; automatic single-checkbox publishing is intentionally deferred.
- Read docs/RUNTIME-MIGRATION.md for source evidence, limits and troubleshooting. The supported runtime is not a comprehensive security audit. Existing upstream renderer Node integration and plaintext API-key storage remain important limitations.

## Update an existing repository using GitHub Desktop
1. Keep the b1r2 ZIP and compiled app as backup. Open your existing builder repository in GitHub Desktop.
2. Press Ctrl+Shift+F to open the repo directory. Extract all b1r4 files directly into it; replace matching files. Keep `.git` intact. Confirm `.github/workflows/native.yml` is directly below the repo root.
3. Return to GitHub Desktop. Select all changes; commit with summary `b1r4 - Git Line Ending Fix`. Click Push origin.
4. Open Actions > Native Windows build and publish > Run workflow. Leave publish and acceptance off, run ID and checksum empty. Start a NEW run, not a rerun of b1r2.
5. Download `native-validated` and `native-evidence`. Extract the new application to a separate folder, close b1r2, copy its backed-up Data to the new folder only after a clean-profile test. See docs/ACCEPTANCE.md.

## GitHub Desktop (first run)
1. Extract this kit into a new empty folder. In GitHub Desktop choose File > New repository; choose the folder's parent and the folder name (or use File > Add local repository and create a repository there when offered). Ensure `.github/workflows/native.yml` is at the repo root, not inside another folder.
2. Commit all kit files. Click Publish repository. Private is recommended for testing; leave Keep this code private selected. No fork or personal access token is needed.
3. On GitHub, open Actions > Native Windows build and publish > Run workflow. Use the default branch. Leave `publish` off and other fields blank/false. If actions are disabled, enable them in Settings > Actions > General, subject to organization policy.
4. When successful, open the run and download **native-validated** (GitHub wraps the inner native ZIP in an artifact ZIP). Download **native-evidence** separately for diagnostics. Extract the inner QuillRelay ZIP to a writable directory. Double-click QuillRelay.exe itself; the tray icon is the UI entry point. See docs/USER-GUIDE.md.
5. Perform the acceptance checklist in docs/ACCEPTANCE.md. Review the runtime support status in BUILD-INFO.json; never approve EOL for real use. This is unsigned and Windows may flag it. Do not disable protection.
6. For an accepted supported-runtime package only: open a new run, set `publish` true, paste the successful test run ID (numeric part of its URL) and exact ZIP SHA256 shown in the summary/checksum, set `acceptance_complete` true. It downloads the same ZIP from the earlier run, verifies its identity and current Electron support, runs publisher dry-run then publishes. Run within seven days of the test artifact. A new builder change requires a new test. Releases retain repo visibility and pruning is off. No repeat compilation or duplicate upload in publishing.

## Files
- `scripts/build.py`: release and dependency resolution, real Windows test, archive creation and records.
- `scripts/adapt.py`: exact precondition-checked source adapter; no line number edits.
- `scripts/portable-init.js`: in-process path setup; `scripts/self-test.js`: diagnostic mode using real startup and settings functions.
- `scripts/publish_check.py`: validates the accepted ZIP and runtime support before calling the shared publisher.
- `tests/`: local unit tests. `docs/`: source audit, user guide, acceptance checklist and limitations.
- `config.json`: compatibility constants and pinned publisher identity. `assets/`: independent original icons.

## Maintenance and rollback
Routine stable desktop releases and compatible dependency updates are resolved automatically within the reviewed runtime and packager ranges. Release tag and desktop version are tracked separately. Changes to the entry point, packaging contract, new integrations, or exact patch anchors stop the build. The resolver chooses the highest stable numeric tag with a desktop manifest; it does not fall back to main or force a patch on incompatible code. The upstream npm lock is reconciled to the exact selected Electron and electron-builder versions; if absent, a lock is generated once per run. Both source lock digest (when present) and resolved lock are recorded. Reproduce with the recorded commit, Node/npm and lock; unsigned Electron packaging may not be byte-identical across runner images. No binary history or LFS. Successful release ZIPs are rollback records, and build evidence is retained inside each ZIP. To reproduce an older build manually use its corresponding source archive and lock; never use an older runtime with newer Data without restoring the matching backup.

`python -m unittest discover -s tests -v` runs local synthetic regression checks; `node --check scripts/portable-init.js` and `node --check scripts/self-test.js` check syntax. Actual Windows startup, external trace audit and user upgrade acceptance are separate. b1r2 is the user-tested filesystem containment baseline. b1r3 Windows compilation, clipboard behavior, profile migration and acceptance remain pending.
