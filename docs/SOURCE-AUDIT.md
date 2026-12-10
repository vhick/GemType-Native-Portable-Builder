# Source-based audit (2026-12-10)
Sources inspected via web, not a local clone. The runtime and actual upstream dependency installation were not executed in the authoring environment.

| Source | Finding | Builder treatment |
|---|---|---|
| https://github.com/riponcm/GemType/releases | v1.0.0 release notes say desktop remains 0.1.5; older release includes Windows ZIP | resolve stable tags numerically, read desktop manifest from exact commit |
| https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/desktop/package.json | JS Electron ^33.0.0, electron-builder ^25.0.0, main.js, pack script, no runtime deps | npm lock resolution, --dir only, x64, direct binary |
| https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/desktop/main.js | settings JSON under app.getPath('userData'); app.whenReady; tray; globalShortcut; single-instance lock; Windows child PowerShell and WScript.Shell | initialize storage before upstream code; atomic settings rename; prevent competing instance; keep user-triggered copy/paste mechanism unchanged |
| https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/desktop/settings.html | key entry, settings save and test, About/update links, unsafe error innerHTML | independent brand, attribution, update route to builder repository, error textContent |
| https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/desktop/popup.html | local Electron renderer | rebrand, keep upstream UI |
| https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/desktop/gemini.js | Gemini HTTP calls, no upstream server | preserve network behavior, no live test in CI |
| https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/desktop/test/gemini.test.js | mock fetch tests | run upstream tests before packaging |
| https://www.electronjs.org/docs/latest/api/app/ | userData/sessionData/logs/crashDumps/temp path options | pre-ready app.setPath and process-only temp/AppData env; test named paths, no claims about pre-JS native traces |
| https://releases.electronjs.org/schedule | Electron 33 EOL April 28, 2025 | test only, production gate checks latest supported patch via official release JSON |
| https://www.electronjs.org/docs/latest/tutorial/electron-timelines | support policy latest three stable major lines, latest minor | gate uses newest patch per three stable major lines; conservative |
| https://github.com/riponcm/GemType/blob/main/NOTICE and https://raw.githubusercontent.com/riponcm/GemType/v1.0.0/TRADEMARK.md | GPLv3 additional attribution and distinct brand | QuillRelay name, independent icon, UI credit, original notices and corresponding source included |
| https://github.com/vhick/portable-release-publisher/releases/tag/v1.1.1 and https://github.com/vhick/portable-release-publisher/commit/cb64f86ac2d8c67506db5832de07f9ff58cbeaeb | published tag resolves to full commit | workflow immutable pin |
| https://raw.githubusercontent.com/vhick/portable-release-publisher/cb64f86ac2d8c67506db5832de07f9ff58cbeaeb/action.yml | composite action accepts files, tag, release-title, tag-prefix, keep-releases, prune, dry-run; no declared outputs | dry-run then real; exact approved ZIP only, checksums via publisher |

## Unknowns and limitations
Lockfile fetch via web did not succeed; the builder discovers actual presence at runtime. No official binary is reused because app startup must be changed. No evidence of persistent service/driver/autostart in inspected main.js; not exhaustive. Electron child processes may initialize before JS, and Windows clipboard/system traces may persist. The host snapshot detects only named paths and directory inventories; full manual Procmon is mandatory. Upstream renderer uses Node integration without context isolation; the error rendering fix is not a complete security audit. Do not claim this kit is free from vulnerabilities. No Windows runner, networked clone, npm install or publisher execution available in authoring environment. Build tool and base Actions references use major tags; only the shared publisher is immutable-pinned. Build is not bit-for-bit reproducible by assertion. Rebuilds may differ when lock absent, runner/toolchain changes or upstream changes. No cross-version known-good profile migration yet. No automatic scheduling; manually trigger test when wanted. Source license and notices must be re-reviewed for each release before public distribution. Independent brand name is an authoring choice, not a trademark clearance search.

## b1r3 addendum
The original upstream manifest remains the audited starting point. See RUNTIME-MIGRATION.md for the new dependency and clipboard compatibility policy; the original audit describes b1r2 upstream and should not be interpreted as the resolved b1r3 dependency version.

## b1r5 publishing addendum
The previously audited publisher action and its script were rechecked at the same immutable commit. The publisher remains responsible for actual release creation and checksums. b1r5 uses automatic prior artifact reuse and a separate review-boundary approval variable; see PRODUCTION.md. The source and portability adapters remain byte-identical to b1r4.


## b1r8 update
The earlier review-boundary approval is historical and no longer used. Direct production publishing is available after mandatory automated checks; see PRODUCTION.md. Manual functionality/security testing remains recommended. The original application source adapter, portable-init.js, runtime policy and self-test.js remain unchanged. The new smoke-test wrapper waits for application executable processes and retries actual directory renaming; it does not relax runtime checks. Current local tests are not live Windows validation.
