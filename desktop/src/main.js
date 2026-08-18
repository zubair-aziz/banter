const fs = require("fs");
const path = require("path");

const {
  app,
  BrowserWindow,
  Menu,
  Tray,
  dialog,
  ipcMain,
  nativeImage,
  shell,
} = require("electron");

const APP_ID = "dev.banter.desktop";
const DEFAULT_SERVER = "http://localhost:5185";
const isSmoke = process.argv.includes("--smoke");

const settingsPath = () => path.join(app.getPath("userData"), "settings.json");
const iconPath = path.join(__dirname, "..", "assets", "icon.png");

let settings = {};
let mainWindow = null;
let tray = null;
let isQuitting = false;
let lastUnread = 0;

function loadSettings() {
  try {
    settings = JSON.parse(fs.readFileSync(settingsPath(), "utf8"));
  } catch {
    settings = {};
  }
}

function saveSettings() {
  try {
    fs.mkdirSync(app.getPath("userData"), { recursive: true });
    fs.writeFileSync(settingsPath(), JSON.stringify(settings, null, 2));
  } catch (err) {
    console.error("Failed to save settings:", err);
  }
}

function serverUrl() {
  return process.env.BANTER_SERVER_URL || settings.serverUrl || null;
}

function normalizeUrl(raw) {
  let url = String(raw || "").trim();
  if (!url) return null;
  if (!/^https?:\/\//i.test(url)) url = `http://${url}`;
  return url.replace(/\/+$/, "");
}

async function fetchWithTimeout(url) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 5000);
  try {
    return await fetch(url, { signal: controller.signal });
  } finally {
    clearTimeout(timer);
  }
}

// Accepts either a single-origin deployment (the URL serves both the app and
// /api/health/) or a dev-style split origin, where the URL serves only the
// Banter web app and the API lives elsewhere.
async function checkHealth(url) {
  try {
    const response = await fetchWithTimeout(`${url}/api/health/`);
    if (response.ok) {
      const contentType = response.headers.get("content-type") || "";
      if (contentType.includes("application/json")) {
        const body = await response.json();
        if (body.status === "ok") return true;
      }
    }
  } catch {
    // fall through to the web-app probe
  }
  try {
    const response = await fetchWithTimeout(`${url}/`);
    if (!response.ok) return false;
    const html = await response.text();
    return html.includes("Banter");
  } catch {
    return false;
  }
}

function sameOrigin(a, b) {
  try {
    return new URL(a).origin === new URL(b).origin;
  } catch {
    return false;
  }
}

function loadPicker(win, errorMessage) {
  const query = errorMessage ? { error: errorMessage } : {};
  win.loadFile(path.join(__dirname, "server-picker.html"), { query });
}

function createWindow() {
  const icon = nativeImage.createFromPath(iconPath);
  const bounds = settings.bounds || {};

  mainWindow = new BrowserWindow({
    width: bounds.width || 1280,
    height: bounds.height || 800,
    x: bounds.x,
    y: bounds.y,
    minWidth: 940,
    minHeight: 600,
    show: false,
    backgroundColor: "#2B2138",
    icon,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      spellcheck: true,
    },
  });

  mainWindow.once("ready-to-show", () => mainWindow.show());

  // External links (target=_blank) open in the system browser.
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: "deny" };
  });

  // Keep in-window navigation on the Banter server; everything else is external.
  mainWindow.webContents.on("will-navigate", (event, url) => {
    const server = serverUrl();
    if (url.startsWith("file://") || (server && sameOrigin(url, server))) return;
    event.preventDefault();
    shell.openExternal(url);
  });

  // The web app titles itself "(N) Banter" when there are unreads.
  mainWindow.webContents.on("page-title-updated", (event, title) => {
    const match = /^\((\d+)\)/.exec(title);
    const unread = match ? Number(match[1]) : 0;
    if (unread > lastUnread && !mainWindow.isFocused()) {
      mainWindow.flashFrame(true);
    }
    lastUnread = unread;
    tray?.setToolTip(unread > 0 ? `Banter — ${unread} unread` : "Banter");
  });
  mainWindow.on("focus", () => mainWindow.flashFrame(false));

  mainWindow.webContents.on("did-finish-load", () => {
    const current = mainWindow.webContents.getURL();
    if (isSmoke && !current.startsWith("file://")) {
      console.log(`SMOKE_OK ${current}`);
      setTimeout(() => {
        isQuitting = true;
        app.quit();
      }, 1500);
    }
  });

  mainWindow.webContents.on(
    "did-fail-load",
    (event, code, description, url, isMainFrame) => {
      if (!isMainFrame || url.startsWith("file://")) return;
      if (isSmoke) {
        console.error(`SMOKE_FAIL ${url} (${code} ${description})`);
        app.exit(1);
        return;
      }
      loadPicker(mainWindow, `Could not reach ${url} (${description}).`);
    }
  );

  // Close hides to tray (like Slack); quit via menu, tray, or Ctrl+Q.
  mainWindow.on("close", (event) => {
    settings.bounds = mainWindow.getBounds();
    saveSettings();
    if (!isQuitting) {
      event.preventDefault();
      mainWindow.hide();
    }
  });
  mainWindow.on("closed", () => {
    mainWindow = null;
  });

  const server = serverUrl();
  if (server) mainWindow.loadURL(server);
  else loadPicker(mainWindow);
}

function showMainWindow() {
  if (!mainWindow) return createWindow();
  mainWindow.show();
  mainWindow.focus();
}

function createTray() {
  const icon = nativeImage
    .createFromPath(iconPath)
    .resize({ width: 16, height: 16 });
  tray = new Tray(icon);
  tray.setToolTip("Banter");
  tray.on("click", showMainWindow);
  tray.setContextMenu(
    Menu.buildFromTemplate([
      { label: "Open Banter", click: showMainWindow },
      { type: "separator" },
      {
        label: "Quit",
        click: () => {
          isQuitting = true;
          app.quit();
        },
      },
    ])
  );
}

function createMenu() {
  Menu.setApplicationMenu(
    Menu.buildFromTemplate([
      {
        label: "File",
        submenu: [
          {
            label: "Change server…",
            click: () => {
              delete settings.serverUrl;
              saveSettings();
              if (mainWindow) loadPicker(mainWindow);
            },
          },
          { type: "separator" },
          {
            label: "Quit",
            accelerator: "CtrlOrCmd+Q",
            click: () => {
              isQuitting = true;
              app.quit();
            },
          },
        ],
      },
      { role: "editMenu" },
      { role: "viewMenu" },
      { role: "windowMenu" },
      {
        label: "Help",
        submenu: [
          {
            label: "About Banter",
            click: () =>
              dialog.showMessageBox({
                type: "info",
                title: "About Banter",
                message: `Banter Desktop ${app.getVersion()}`,
                detail: "Open-source team chat.\nhttps://github.com/banter",
              }),
          },
        ],
      },
    ])
  );
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", showMainWindow);

  app.whenReady().then(() => {
    app.setAppUserModelId(APP_ID);
    loadSettings();

    // The web app uses the Notification API for mentions and DMs.
    const { session } = require("electron");
    session.defaultSession.setPermissionRequestHandler(
      (webContents, permission, callback) => {
        callback(permission === "notifications");
      }
    );

    createMenu();
    createTray();
    createWindow();

    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });
}

app.on("before-quit", () => {
  isQuitting = true;
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

ipcMain.handle("banter:set-server", async (event, raw) => {
  const url = normalizeUrl(raw);
  if (!url) return { ok: false, error: "Enter your Banter server address." };
  const healthy = await checkHealth(url);
  if (!healthy) {
    return {
      ok: false,
      error: `Could not reach a Banter server at ${url} (GET /api/health/ failed).`,
    };
  }
  settings.serverUrl = url;
  saveSettings();
  mainWindow?.loadURL(url);
  return { ok: true };
});

ipcMain.handle("banter:get-info", () => ({
  version: app.getVersion(),
  platform: process.platform,
  defaultServer: DEFAULT_SERVER,
}));
