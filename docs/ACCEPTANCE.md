# Acceptance and release gate
Automated Windows checks in the workflow: upstream mock API tests, x64 PE signature, required runtime payload, direct real app startup using a diagnostic switch, tray/hotkey and popup loading, first-run Settings UI, real settings write/read, clipboard text roundtrip and clear, renderer IPC, restart, folder move and SUBST drive alias, named host-path snapshot, ZIP CRC, source archive, SHA256. A diagnostic switch is for tests only and not needed for normal use. It never makes an API request. Host-path snapshot is limited to named directories and filename inventory; it is not a full disk/registry trace. A runner GUI or hotkey conflict can fail the test; do not bypass it.

Manual checks before production (on disposable Windows VM or test account, not your main profile):
- [ ] Verify ZIP SHA256 and BUILD-INFO.json, Electron current supported patch, upstream license and required attribution, independent name/icon, unsigned status and security review. Check dependency vulnerability and Chromium/Electron advisories. If unsupported, stop.
- [ ] Extract to writable folder including spaces; run actual EXE by double-click without switches. Settings and tray work. Verify no hidden installer or startup registration. Close, relaunch, check persistent preferences.
- [ ] Run Microsoft Sysinternals Process Monitor: filter QuillRelay.exe and its child processes (including PowerShell). Inspect CreateFile/WriteFile/registry writes during launch, idle, save, hotkey, restart, quit and a disposable crash scenario. Look in Roaming, Local, ProgramData, Temp and registry. Review Crashpad startup especially. System-owned Windows telemetry/security/audit records are not application-owned; do not remove them. Any app-owned persistent escape is a blocker; provide PML/event paths, no secrets.
- [ ] With supported runtime only, use a disposable API key/non-sensitive test text; verify Fix, Improve, Shorten, Formal, Casual, Replace/Copy, clipboard restoration, foreground focus, Settings Save & test and hotkey. Do not test elevated apps or password fields. Revoke test key when finished.
- [ ] Quit, move the entire directory onto another drive or USB; test relaunch and saved settings. Make sure the prior directory does not reappear.
- [ ] Check single-instance handling, tray quit, read-only location failure (no host fallback), and crash/settings recovery. On a test copy only, simulate corrupt settings and confirm it is not silently reset.
- [ ] Backup previous accepted Data; extract new build to a clean directory and copy Data as documented. Verify existing settings, then rollback using the previous backup. First release: test reinstall/re-extraction and relocation; record that actual cross-version migration has no prior baseline.
- [ ] Preserve evidence privately (screenshots with API keys masked, trace, versions, date, exact ZIP digest). Only then set NATIVE_APPROVED_REVIEW to the accepted Review ID and enable publish as described in PRODUCTION.md. The builder reuses the exact validated ZIP when possible; compatible new inputs under the same review boundary are automatically tested before publication. No production claim from static checks alone.

## Supported-runtime upgrade-specific acceptance
- [ ] Verify the resolved Electron runtime in BUILD-INFO.json and runtime-policy.json. Confirm the actual runtime matches the Windows smoke evidence.
- [ ] Test the new supported-runtime build with a clean profile before copying b1r2 Data. Quit both copies; keep an untouched b1r2 backup. Copy Data, launch the new build, verify settings, hotkey and real copy/replace flow. Do not use a migrated profile with b1r2.
- [ ] Check clipboard restoration with ordinary text; upstream only preserves text, not every format. Test every writing action using a disposable key and non-sensitive sample text.
- [ ] Repeat host filesystem inspection because Electron/Chromium has changed. Record new traces, including WER/Crashpad, if present.
- [ ] Confirm upstream renderer risks are acceptable; a supported Electron version is not proof of complete application security.

## b1r7 production acceptance
- [ ] Confirm the first run without publish creates the native test artifact and displays a review ID.
- [ ] After completing the manual checks, set the repository variable as described in PRODUCTION.md.
- [ ] Run with publish on. Confirm both publisher steps and the release assets/checksums.
- [ ] Run again without force; identical inputs should skip an already validated release.
- [ ] Keep the original b1r4 build and its Data backup.

- [ ] Verify the successful test run has just one validated artifact, three-day retention; no separate evidence artifact.
- [ ] Publish the accepted exact package: expect no new transfer if the previous artifact was reusable. Verify release SHA256 and confirm the consumed artifact disappears after cleanup.
- [ ] Test approved fresh production when inputs change; only one temporary transfer, deleted after verified publication. Verify failure/cleanup logs if it remains.
- [ ] Review ID: docs/version-only source changes and compatible lock updates can preserve approval; executable, licensing, manifest or major changes require review. Never approve based only on version number.

- [ ] Check release checksum verification accepts its actual format, and consumed artifact disappears only after verification.
