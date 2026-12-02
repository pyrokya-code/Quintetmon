// Quintetmon for Windows (portable): a window on the game the bot serves (config.json "server"). Sign-in (Discord,
// Google) happens in the user's browser and comes back through the quintetmon:// link, which this app registers.
const { app, BrowserWindow, ipcMain, shell, Menu } = require("electron");
const path = require("path");
const { server } = require("./config.json");

const SCHEME = "quintetmon";
process.env.QUINTETMON_VERSION = app.getVersion();
let win = null;

// the portable .exe unpacks itself to a temporary folder on every run: the link must start the .exe itself
const exe = process.env.PORTABLE_EXECUTABLE_FILE || process.execPath;
if (process.defaultApp) app.setAsDefaultProtocolClient(SCHEME, process.execPath, [path.resolve(process.argv[1])]);
else app.setAsDefaultProtocolClient(SCHEME, exe);

const linkIn = (argv) => argv.find((a) => typeof a === "string" && a.startsWith(`${SCHEME}://`));

if (!app.requestSingleInstanceLock()) {
  app.quit();                                   // the browser's quintetmon:// link reaches the running app instead
} else {
  app.on("second-instance", (_e, argv) => {
    const url = linkIn(argv);
    if (win) {
      if (url) win.webContents.send("deep-link", url);
      if (win.isMinimized()) win.restore();
      win.focus();
    }
  });

  app.whenReady().then(() => {
    Menu.setApplicationMenu(null);
    win = new BrowserWindow({
      width: 1100, height: 820, minWidth: 380, minHeight: 600, backgroundColor: "#0f1218", title: "Quintetmon",
      icon: path.join(__dirname, "build", "icon.png"),
      webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true, sandbox: true },
    });
    const allowed = new URL(server).origin;
    win.webContents.setWindowOpenHandler(({ url }) => {      // links that open a new window: the user's browser
      if (/^https?:/.test(url)) shell.openExternal(url);
      return { action: "deny" };
    });
    win.webContents.on("will-navigate", (e, url) => {        // the window only ever shows the game
      if (new URL(url).origin !== allowed) { e.preventDefault(); if (/^https?:/.test(url)) shell.openExternal(url); }
    });
    win.loadURL(server).catch(() => win.loadFile(path.join(__dirname, "build", "offline.html")).catch(() => {}));
    const first = linkIn(process.argv);                      // started by the link itself
    if (first) win.webContents.once("did-finish-load", () => win.webContents.send("deep-link", first));
  });

  ipcMain.handle("open-external", (_e, url) => {
    if (/^https:\/\//.test(url)) return shell.openExternal(url);
  });
  app.on("window-all-closed", () => app.quit());
}
