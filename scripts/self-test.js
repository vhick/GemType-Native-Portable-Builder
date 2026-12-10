'use strict';
// Invoked only after the real application has created its tray and windows.
const {app} = require('electron');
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
      saveSettings({...current,nativeTest:token});
    } else if (mode.endsWith('=read')) {
      if (current.nativeTest!==token) throw Error('Settings not preserved');
    } else throw Error('Invalid self-test mode');
    fs.writeFileSync(result, JSON.stringify({ok:true, paths:p, mode, electron:process.versions.electron}));
    app.quit();
  } catch (e) {
    fs.writeFileSync(result,JSON.stringify({ok:false,error:String(e)}));
    app.exit(1);
  }
};
