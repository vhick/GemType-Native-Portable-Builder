# QuillRelay native usage
Independent modified build, based on GemType by Ripon Chandra Malo (Matily), https://github.com/riponcm/GemType. Not endorsed by the upstream project.

Extract the entire ZIP into a writable dedicated folder. Start `QuillRelay.exe` directly. The first run opens Settings; the application remains in the system tray. Ctrl+Shift+G processes selected text using the upstream Gemini API integration. Use the tray menu to quit completely. A network connection and your own API key are needed for real AI requests. Do not use real keys with an unsupported Electron test build.

`Data/Profile/settings.json` stores preferences and the API key in **plain JSON**, not an encrypted vault. Protect the drive, backups and directory access. Do not upload Data or share your configured copy. Other Data subdirectories contain Chromium session information, caches, logs, crashes, app data and temp files. Windows may independently record execution, clipboard history, system security or error reports. The app cannot guarantee privacy from the operating system or other local software. Upstream clipboard behavior restores text only, not every clipboard format.

## Update safely
1. Quit through the tray; ensure no QuillRelay.exe processes remain. Keep the previous extracted app and a separate backup of its Data, including empty directories. Avoid syncing a live profile.
2. Extract the new ZIP into a **new** directory. Do not merge binaries in place. Copy the old Data directory to the new directory before first launch. The shipped ZIP never includes Data.
3. Open the new EXE; check settings and the hotkey. Use a non-sensitive test. Confirm the new runtime is supported. Keep your backup until stable. For rollback, quit and run the old directory with its original pre-upgrade Data, not the new runtime's potentially migrated profile. New settings made after upgrading will not be in the old backup. No automatic import from host AppData; if migrating, close upstream and copy only your verified upstream settings.json into the new Data/Profile directory. Never move or erase upstream files.
