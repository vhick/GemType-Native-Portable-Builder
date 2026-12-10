'use strict';
// Invoked only after the real application has created its tray and windows.
const {app, clipboard} = require('electron');
const fs = require('fs');
const path = require('path');
const {data, folders} = require('./portable-init');
module.exports = async function (loadSettings, saveSettings, popup, settingsWin, hotkeyOK) {
  const mode = process.argv.find(x=>x.startsWith('--native-self-test='));
  if (!mode) return;
  const result = path.join(data,'native-self-test.json');
  try {
    if (!hotkeyOK || !popup || popup.isDestroyed()) throw Error('Tray/hotkey/popup initialization failed');
    const until = Date.now()+12000;
    while (popup.webContents.isLoading() && Date.now()<until) await new Promise(r=>setTimeout(r,100));
    if (await popup.webContents.executeJavaScript('document.readyState') !== 'complete') throw Error('Popup not loaded');
    // Runs only in isolated GitHub runner test profiles, never ordinary startup.
    const priorClipboard = await clipboard.readText();
    try {
      await clipboard.writeText('quillrelay-ci-clipboard-7148');
      if (await clipboard.readText() !== 'quillrelay-ci-clipboard-7148') throw Error('Clipboard roundtrip failed');
      await clipboard.clear();
      if (await clipboard.readText() !== '') throw Error('Clipboard clear failed');
    } finally { await clipboard.writeText(priorClipboard); }
    const ipc = await popup.webContents.executeJavaScript(`require('electron').ipcRenderer.invoke('app:info')`);
    if (!ipc || ipc.version !== app.getVersion()) throw Error('Renderer IPC failed');
    const p = {};
    for (const [name, dir] of Object.entries(folders)) {
      p[name] = app.getPath(name);
      if (fs.realpathSync(p[name]) !== fs.realpathSync(path.join(data,dir))) throw Error('Path mismatch '+name);
    }
    const token = 'native-test-only-7148';
    const current = loadSettings();
    if (mode.endsWith('=write')) {
      if (current.apiKey || current.nativeTest) throw Error('Refusing to test on existing user profile');
      if (!settingsWin || settingsWin.isDestroyed()) throw Error('First-run settings not opened');
      while (settingsWin.webContents.isLoading() && Date.now()<until) await new Promise(r=>setTimeout(r,100));
      if (!await settingsWin.webContents.executeJavaScript('!!document.getElementById("apiKey")')) throw Error('Settings UI missing');
      const stored = await settingsWin.webContents.executeJavaScript(`require('electron').ipcRenderer.invoke('settings:get')`);
      if (!stored || typeof stored !== 'object') throw Error('Settings IPC failed');
      saveSettings({...current,nativeTest:token});
    } else if (mode.endsWith('=read')) {
      if (current.nativeTest!==token) throw Error('Settings not preserved');
    } else throw Error('Invalid self-test mode');
    fs.writeFileSync(result, JSON.stringify({ok:true, paths:p, mode, electron:process.versions.electron, clipboard_roundtrip:true, renderer_ipc:true}));
    app.quit();
  } catch (e) {
    fs.writeFileSync(result,JSON.stringify({ok:false,error:String(e)}));
    app.exit(1);
  }
};
