const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("banterDesktop", {
  isDesktop: true,
  setServer: (url) => ipcRenderer.invoke("banter:set-server", url),
  getInfo: () => ipcRenderer.invoke("banter:get-info"),
});
