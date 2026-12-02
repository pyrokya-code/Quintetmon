// What the game's page may ask of the desktop app: open a page in the user's browser (sign-in, links) and hear the
// quintetmon:// link the browser sign-in comes back with. Nothing else of the computer is reachable from the page.
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("QuintetmonDesktop", {
  version: process.env.QUINTETMON_VERSION || "",
  openExternal: (url) => ipcRenderer.invoke("open-external", String(url)),
  onDeepLink: (cb) => ipcRenderer.on("deep-link", (_e, url) => cb(url)),
});
