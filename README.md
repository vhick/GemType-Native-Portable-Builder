# QuillRelay — Native Windows builder (GemType-derived), b1r2

Independent modified build based on GemType by Ripon Chandra Malo (Matily), https://github.com/riponcm/GemType. Not official or endorsed. Windows x64 only; no installer or launcher. This kit is a source-based first implementation, not a Windows-certified build. The current upstream Electron 33 runtime is EOL; production publishing is intentionally blocked until a supported, fully patched version within the upstream declared dependencies can be built and accepted. Do not use an EOL test build with real credentials or sensitive text.

## b1r2 — Windows UTF-8 fix
Fixes the b1r1 regression fixture encoding failure (Windows code page 1252, byte 0x97). All Python pathlib text I/O explicitly uses UTF-8; workflow enables Python UTF-8 mode and treats implicit encoding warnings during tests as errors. No portability or publisher checks are disabled. For an existing builder repository, extract this kit directly over the existing files, commit and push, then start a fresh test run.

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
Routine stable desktop releases and compatible semver dependency updates are resolved automatically. Release tag and desktop version are tracked separately. Changes to the entry point, packaging contract, new integrations, or exact patch anchors stop the build. The resolver chooses the highest stable numeric tag with a desktop manifest; it does not fall back to main or force a patch on incompatible code. The npm lock is used as-is when available; if absent, a lock is generated once per run and preserved in evidence and corresponding source. Reproduce with the recorded commit, Node/npm and lock; unsigned Electron packaging may not be byte-identical across runner images. No binary history or LFS. Successful release ZIPs are rollback records, and build evidence is retained inside each ZIP. To reproduce an older build manually use its corresponding source archive and lock; never use an older runtime with newer Data without restoring the matching backup.

`python -m unittest discover -s tests -v` runs local synthetic regression checks; `node --check scripts/portable-init.js` and `node --check scripts/self-test.js` check syntax. Actual Windows startup, external trace audit and user upgrade acceptance are separate. No known-good Windows baseline exists yet.
