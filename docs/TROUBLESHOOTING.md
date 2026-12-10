# Troubleshooting
- `UnicodeDecodeError` with byte `0x97` during builder regression checks: b1r1 wrote a fixture using the Windows locale rather than UTF-8. Update to b1r2, commit and push, then start a new workflow run. Do not skip the regression tests or use lossy decoding.
- `NO_STABLE_RELEASE` / API failures: retry later; check repository and GitHub API status. No fallback to moving main.
- `ADAPTER_DRIFT`, `MANIFEST_DRIFT`, `NEW_STORAGE_OR_INTEGRATION_REVIEW_REQUIRED`: inspect the newly tagged main.js, UI and manifest; adapt exact anchors only after reviewing startup storage and new child processes. Keep earlier releases.
- `UNVERIFIED_NPM_SOURCE`, `LOCK_FORMAT_UNSUPPORTED`, `NPM_VERSION_REVIEW_REQUIRED`: review dependency source/integrity and toolchain declarations; do not bypass. npm lock may be newly generated if upstream does not provide one. If Node engines change, resolver uses declaration; unsupported versions fail for manual review.
- `WINDOWS_SMOKE_NO_RESULT`, `HOST_PATH_CHANGE_REQUIRES_REVIEW`: examine evidence and run log. Check hotkey conflicts or GUI availability. Use disposable Windows test environment and Process Monitor. Do not remove host files or weaken runtime checks.
- `ELECTRON_EOL_OR_OUTDATED_PATCH`: upstream Electron dependency is unsupported or behind the latest patch. Wait for a compatible source update or develop and separately validate an explicit dependency migration. The original Electron 33 build is test-only.
- `BUILDER_CHANGED_SINCE_TEST`: rerun test on default branch and review the new compatibility ID. If artifact expired, run test again. If publisher rejects an existing tag, do not overwrite; retain existing release. A different actual dependency/runner input yields a new fingerprint; for a deliberately changed build increment builder revision.
- If Windows flags unsigned software, do not disable Defender/SmartScreen or other safeguards; inspect source and signing status and consult local policy. Use a test VM.

## b1r3 runtime migration
- `ELECTRON_REGISTRY_SYNC_PENDING`: official release not yet published to npm; retry a fresh run after registry synchronization. No older-runtime fallback.
- `NO_REVIEWED_SUPPORTED_ELECTRON`: no supported major remains in the reviewed range; inspect breaking changes before raising the ceiling in config.json.
- `CLIPBOARD_ADAPTER_DRIFT` / `ELECTRON_API_REVIEW_REQUIRED`: upstream changed source; review actual code before adjusting anchors.
- `ELECTRON_PATCH_CHANGED_DURING_BUILD`: a newer patch appeared during build. Run again; the older package is not published.
- `EBADENGINE`: inspect actual Node requirement in npm error and runtime-policy evidence; never disable engine strict.
- Clipboard or renderer smoke failure: upload full workflow logs and, if available, embedded BUILD-INFO.json / WINDOWS-SMOKE.json (no credentials). Do not disable smoke checks.

## b1r4 — Native storage integrity test fails on Windows

If `test_native_storage_unchanged` reports `7dec1cb7...` instead of `5f8c3c18...`, the original source was converted to CRLF. b1r4 normalizes CRLF only for the source-baseline test and includes `.gitattributes` to enforce LF. Commit all updated files, including the new dotfile, then start a new workflow. Do not change global Git settings or disable the integrity test. Package SHA-256 verification remains byte-exact.

## b1r6 production diagnostics
- `MANUAL_REVIEW_REQUIRED` / review ID mismatch: complete the acceptance checklist on the new test ZIP; set repository variable NATIVE_APPROVED_REVIEW to the Review ID, not checksum. When approval is missing, the build is test-only.
- `RELEASE_TAG_COLLISION_OR_INCOMPLETE`, `EXISTING_TAG_WITHOUT_RELEASE`, `RELEASE_ASSET_DIGEST_MISMATCH_OR_UNAVAILABLE`: stop and inspect the existing release/tag or API response. Do not delete unrelated releases or overwrite assets.
- `PREPARED_INPUT_CHANGED`, `BUILD_IDENTITY_MISMATCH`, `TRANSFER_SHA256_MISMATCH`: do not publish; investigate provenance and artifact integrity.
- Prior artifact missing/expired: new run may compile instead. Force rebuild bypasses test reuse, but never overwrites an existing verified release.
- Publication skipped: read the run summary. An identical existing release or a missing approval is an expected skip, not a compilation error.

- `SOURCE_SPECIAL_FILE_REVIEW_REQUIRED`, `SOURCE_CONTRACT_INCOMPLETE`, `SOURCE_INDEX_REVIEW_REQUIRED`: inspect the tracked source structure; do not weaken file checks.
- `ARTIFACT_OWNERSHIP_MISMATCH`, `UNTRUSTED_ARTIFACT_RUN`, `TRANSFER_OWNERSHIP_MISMATCH`: refuse download/deletion; start a fresh run on the default branch and inspect metadata. A rerun of only failed jobs can have an old transfer attempt ID; use a fresh workflow.
- `PUBLISHED_RELEASE_DIGEST_MISMATCH`, `RELEASE_CHANGED_SINCE_BUILD`: leave artifact intact; inspect release and compare exact checksum. Do not overwrite.
- Cleanup API denied or interrupted: the release may already be valid. Check release assets and digest, then delete only the consumed artifact via its original workflow run if needed. Old artifacts are not swept automatically.
- Reused test artifact: find its link in the run Summary; there is no new artifact on the current run.

## b1r7 — recover an already published b1r6 release

Do not rebuild or overwrite the release merely to recover a retained artifact. Open the published release and download its application ZIP and SHA256SUMS.txt. In PowerShell, from the download directory:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\QuillRelay-0.1.5-b1r6-native-x64-579054dc8e1a2dec.zip'
Get-Content -LiteralPath '.\SHA256SUMS.txt'
```

The accepted ZIP digest recorded in run 48502032994 is `18a1e30c6fc91bb77a103a4c7639d026863f097bb7b5a235e1e4b3d38dd0a9b7`. Verify the release checksum lists the exact same filename and digest and the downloaded ZIP independently hashes to that digest (case insensitive). Only then delete the consumed artifact `native-validated-579054dc8e1a2dec` (ID 16379477523) from the original test run 48500073198, using the artifact delete control. Do not delete the release, tag, or unrelated artifacts. If anything differs, retain both and investigate. The original failed run will stay failed; no need to rerun it.

For later builds, install b1r7 through GitHub Desktop. Its full builder fingerprint changes, so a new Review ID is needed after a new test. It creates a new b1r7 build identity; it does not retroactively rename, overwrite, or clean up b1r6 releases. To conserve storage, you may defer the b1r7 test until the next upstream update. For an unexpected checksum error, upload the actual release SHA256SUMS.txt and log. Do not disable integrity checks.
