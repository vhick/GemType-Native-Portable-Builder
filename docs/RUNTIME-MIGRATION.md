# b1r3 runtime migration audit — December 10, 2026

Baseline: b1r2 Windows CI successful; user reports no application-owned host files/folders. `scripts/portable-init.js`, `scripts/adapt.py`, icons and user-data layout are unchanged byte for byte. The migration adds a second, targeted clipboard adapter. No external launcher or installer.

## Source evidence
- Upstream desktop manifest: https://github.com/riponcm/GemType/blob/v1.0.0/desktop/package.json — Electron ^33.0.0; electron-builder ^25.0.0; npm, no runtime npm dependencies.
- Main source: https://github.com/riponcm/GemType/blob/v1.0.0/desktop/main.js — clipboard operations occur in async functions, so awaiting existing calls is appropriate. Exact anchors cover two reads, one clear and four writes. Renderer uses IPC, not direct clipboard calls in audited source.
- Electron supported releases: https://releases.electronjs.org/ and https://releases.electronjs.org/schedule — three supported stable major lines 43, 44, 45 at authoring; latest visible patches 43.9.2, 44.12.2, 45.7.0 (publication may vary). No version hardcoded as target.
- Policy: https://www.electronjs.org/docs/latest/tutorial/electron-timelines — three stable major lines; latest minor per line.
- Breaking changes: https://www.electronjs.org/docs/latest/breaking-changes — Electron 42 changed binary acquisition; 44 changed clipboard to promises and removed renderer clipboard access; 45 introduces WER naming issue with older packagers. Windows x64 retained.
- Packager changelog: https://www.electron.build/changelog/ — electron-builder 26.18.1 contains the WER DLL rename fix for Electron 45. v27 has breaking configuration and runtime changes; not automatically adopted.
- Artifact actions: https://github.com/actions/upload-artifact/blob/v6/action.yml and https://github.com/actions/download-artifact/blob/v7/action.yml — Node 24 and compatible inputs.
- Release publisher: https://github.com/vhick/portable-release-publisher/blob/v1.1.1/action.yml — existing verified immutable reference retained.

## Policy and constraints
Use npm registry metadata to interpret upstream semver, stable Electron release metadata to choose the exact supported patch, and the latest stable electron-builder 26.x at or above 26.18.1. Never select a prerelease, EOL patch, or major above reviewed ceiling 45. If future Electron versions require newer APIs, stop rather than silently adopt. This is a conservative compatibility boundary, not certification of every patch. Existing upstream Node range or Node 22 fallback plus npm engine strict are preserved; incompatible engines stop safely. No automated fallback to another major on a failed build. Lock reconciliation changes dependencies as necessary; lock integrity and actual installed versions checked. The selected runtime is verified in real Windows startup and rechecked at packaging and publication time. Exact source and resolved lock included. Reproducibility is not guaranteed byte-identical across runner updates.

## Remaining risks
Electron support does not certify the application: upstream enables Node integration and disables context isolation in local renderers, stores API key in plaintext, and restores clipboard text only. No comprehensive renderer hardening or secret storage migration is included. A full source/security review and acceptance are required before publishing. New runtime changes can introduce new host files; CI checks named host directories only, not full registry or filesystem. Windows application execution, real Gemini calls, upgrade from actual b1r2 and publisher execution have not been performed for b1r3 in the authoring environment. This describes the original b1r3 policy. b1r4 later passed Windows CI and user functionality testing. b1r5 uses the review-boundary approval and automatic checksum/reuse policy in PRODUCTION.md. No release publication in test runs.


## b1r8 update
The earlier review-boundary approval is historical and no longer used. Direct production publishing is available after mandatory automated checks; see PRODUCTION.md. Manual functionality/security testing remains recommended. The original application source adapter, portable-init.js, runtime policy and self-test.js remain unchanged. The new smoke-test wrapper waits for application executable processes and retries actual directory renaming; it does not relax runtime checks. Current local tests are not live Windows validation.
