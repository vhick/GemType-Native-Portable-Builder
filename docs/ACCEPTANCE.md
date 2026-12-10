# Acceptance and release gate
Automated Windows checks in the workflow: upstream mock API tests, x64 PE signature, required runtime payload, direct real app startup using a diagnostic switch, tray/hotkey and popup loading, first-run Settings UI, real settings write/read, clipboard text roundtrip and clear, renderer IPC, restart, folder move and SUBST drive alias, named host-path snapshot, ZIP CRC, source archive, SHA256. A diagnostic switch is for tests only and not needed for normal use. It never makes an API request. Host-path snapshot is limited to named directories and filename inventory; it is not a full disk/registry trace. A runner GUI or hotkey conflict can fail the test; do not bypass it.

Recommended manual checks (not an automated publication gate) (on disposable Windows VM or test account, not your main profile):
- [ ] Verify ZIP SHA256 and BUILD-INFO.json, Electron current supported patch, upstream license and required attribution, independent name/icon, unsigned status and security review. Check dependency vulnerability and Chromium/Electron advisories. If unsupported, stop.
- [ ] Extract to writable folder including spaces; run actual EXE by double-click without switches. Settings and tray work. Verify no hidden installer or startup registration. Close, relaunch, check persistent preferences.
- [ ] Run Microsoft Sysinternals Process Monitor: filter QuillRelay.exe and its child processes (including PowerShell). Inspect CreateFile/WriteFile/registry writes during launch, idle, save, hotkey, restart, quit and a disposable crash scenario. Look in Roaming, Local, ProgramData, Temp and registry. Review Crashpad startup especially. System-owned Windows telemetry/security/audit records are not application-owned; do not remove them. Any app-owned persistent escape is a blocker; provide PML/event paths, no secrets.
- [ ] With supported runtime only, use a disposable API key/non-sensitive test text; verify Fix, Improve, Shorten, Formal, Casual, Replace/Copy, clipboard restoration, foreground focus, Settings Save & test and hotkey. Do not test elevated apps or password fields. Revoke test key when finished.
- [ ] Quit, move the entire directory onto another drive or USB; test relaunch and saved settings. Make sure the prior directory does not reappear.
- [ ] Check single-instance handling, tray quit, read-only location failure (no host fallback), and crash/settings recovery. On a test copy only, simulate corrupt settings and confirm it is not silently reset.
- [ ] Backup previous accepted Data; extract new build to a clean directory and copy Data as documented. Verify existing settings, then rollback using the previous backup. First release: test reinstall/re-extraction and relocation; record that actual cross-version migration has no prior baseline.
- [ ] Preserve evidence privately (screenshots with API keys masked, trace, versions, date, exact ZIP digest). The b1r8 builder has no approval variable; when publishing is selected, all mandatory automated checks must pass. Manual testing is still recommended. No production claim from static checks alone.

## Supported-runtime upgrade-specific acceptance
- [ ] Verify the resolved Electron runtime in BUILD-INFO.json and runtime-policy.json. Confirm the actual runtime matches the Windows smoke evidence.
- [ ] Test the new supported-runtime build with a clean profile before copying b1r2 Data. Quit both copies; keep an untouched b1r2 backup. Copy Data, launch the new build, verify settings, hotkey and real copy/replace flow. Do not use a migrated profile with b1r2.
- [ ] Check clipboard restoration with ordinary text; upstream only preserves text, not every format. Test every writing action using a disposable key and non-sensitive sample text.
- [ ] Repeat host filesystem inspection because Electron/Chromium has changed. Record new traces, including WER/Crashpad, if present.
- [ ] Confirm upstream renderer risks are acceptable; a supported Electron version is not proof of complete application security.

## b1r8 production acceptance
- [ ] Start a fresh run with Publish validated release checked and Force compilation unchecked; no repository variable required.
- [ ] Confirm child-process shutdown and actual relocation (including SUBST) pass; bounded retry handles transient locks, not permanent ones.
- [ ] Confirm both publisher steps succeed and the exact ZIP and SHA256SUMS.txt appear in Releases.
- [ ] Verify the consumed transfer/test artifact disappears; if cleanup warns, inspect summary and expiry.
- [ ] Run again with identical inputs and force unchecked: expect a verified release skip (runner/toolchain/lock changes may yield a new identity).
- [ ] Optional test-only run: expect one three-day artifact, no release (unless identical release already exists and is skipped).
- [ ] Keep b1r4 and its original Data backup. Do not claim full manual validation from CI alone.
