'use strict';
// Runs in the actual Electron main process, before upstream initialization.
const { app } = require('electron');
const fs = require('fs');
const path = require('path');
if (!app.isPackaged || process.platform !== 'win32') throw new Error('NATIVE_PACKAGED_WINDOWS_REQUIRED');
if (app.isReady()) throw new Error('NATIVE_INIT_TOO_LATE');
const root = path.dirname(process.execPath);
const data = path.join(root, 'Data');
const folders = { appData:'AppData', userData:'Profile', sessionData:'Session', logs:'Logs', crashDumps:'CrashDumps', temp:'Temp' };
for (const [name, folder] of Object.entries(folders)) {
  const target = path.join(data, folder);
  fs.mkdirSync(target, {recursive:true});
  app.setPath(name, target);
  if (fs.realpathSync(app.getPath(name)) !== fs.realpathSync(target)) throw new Error('NATIVE_PATH_MISMATCH: '+name);
}
app.setAppLogsPath(path.join(data,'Logs'));
// Only this process and children inherit these variables, not the host system.
process.env.TEMP = process.env.TMP = path.join(data,'Temp');
process.env.APPDATA = process.env.LOCALAPPDATA = path.join(data,'AppData');
module.exports = {root, data, folders};
