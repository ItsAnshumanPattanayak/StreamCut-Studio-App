const { app, BrowserWindow, Menu, dialog, ipcMain, shell } = require("electron");
const { spawn, execFile } = require("child_process");
const fs = require("fs");
const http = require("http");
const net = require("net");
const path = require("path");

const isDev = !app.isPackaged;
let mainWindow = null;
let backendProc = null;
let backendPort = 8000;
let activeDataDir = null;
let isQuitting = false;

function isDirWritable(dirPath) {
  try {
    fs.mkdirSync(dirPath, { recursive: true });
    const probe = path.join(dirPath, `.write_test_${process.pid}`);
    fs.writeFileSync(probe, "ok");
    fs.unlinkSync(probe);
    return true;
  } catch {
    return false;
  }
}

function resolvePaths() {
  const exeDir = path.dirname(process.execPath);
  const resourcesDir = isDev
    ? path.resolve(__dirname, "..", "staged")
    : process.resourcesPath;

  const portableMarker = path.join(exeDir, "portable.mode");
  const isPortable =
    process.env.STREAMCUT_PORTABLE === "1" || fs.existsSync(portableMarker);

  let dataDir;
  if (process.env.STREAMCUT_DATA_DIR) {
    dataDir = process.env.STREAMCUT_DATA_DIR;
  } else if (isPortable) {
    const portableData = path.join(exeDir, "StreamCutData");
    if (isDirWritable(portableData)) {
      dataDir = portableData;
    } else {
      dataDir = path.join(
        process.env.LOCALAPPDATA || app.getPath("userData"),
        "StreamCut Studio",
        "data"
      );
    }
  } else {
    dataDir = path.join(
      process.env.LOCALAPPDATA || app.getPath("userData"),
      "StreamCut Studio",
      "data"
    );
  }

  fs.mkdirSync(dataDir, { recursive: true });
  fs.mkdirSync(path.join(dataDir, "logs"), { recursive: true });

  const backendExe = isDev
    ? path.join(resourcesDir, "backend", "streamcut-backend.exe")
    : path.join(resourcesDir, "backend", "streamcut-backend.exe");

  const frontendDir = path.join(resourcesDir, "frontend");

  return {
    exeDir,
    resourcesDir,
    dataDir,
    backendExe,
    frontendDir,
    isPortable,
  };
}

function findAvailablePort(preferredPort = 8000) {
  return new Promise((resolve, reject) => {
    const tester = net.createServer();
    tester.unref();
    tester.once("error", () => {
      const fallback = net.createServer();
      fallback.unref();
      fallback.once("error", reject);
      fallback.listen(0, "127.0.0.1", () => {
        const addr = fallback.address();
        const chosen = typeof addr === "object" && addr ? addr.port : 18000;
        fallback.close(() => resolve(chosen));
      });
    });
    tester.listen(preferredPort, "127.0.0.1", () => {
      tester.close(() => resolve(preferredPort));
    });
  });
}

function checkHealth(port) {
  return new Promise((resolve) => {
    const req = http.get(
      {
        hostname: "127.0.0.1",
        port,
        path: "/api/health",
        timeout: 1500,
      },
      (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      }
    );
    req.on("error", () => resolve(false));
    req.on("timeout", () => {
      req.destroy();
      resolve(false);
    });
  });
}

function readLogTail(logPath, maxLines = 35) {
  try {
    if (!fs.existsSync(logPath)) return "No backend log recorded yet.";
    const content = fs.readFileSync(logPath, "utf-8");
    const lines = content.trim().split(/\r?\n/);
    return lines.slice(-maxLines).join("\n");
  } catch (err) {
    return String(err);
  }
}

function buildLoadingHtml(statusText = "Starting StreamCut Studio engine...") {
  return `data:text/html;charset=utf-8,${encodeURIComponent(`<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<title>StreamCut Studio</title>
<style>
  html, body {
    margin: 0; padding: 0; height: 100%;
    background: #090b10; color: #e2e8f0;
    font-family: "Segoe UI", -apple-system, sans-serif;
    display: flex; align-items: center; justify-content: center;
  }
  .card {
    text-align: center; padding: 40px 48px;
    border-radius: 20px; border: 1px solid rgba(139, 92, 246, 0.25);
    background: #0e121b; box-shadow: 0 24px 60px rgba(0,0,0,0.6);
    max-width: 440px;
  }
  .badge {
    width: 64px; height: 64px; margin: 0 auto 20px;
    border-radius: 16px;
    background: linear-gradient(135deg, #7c3aed, #d946ef);
    display: flex; align-items: center; justify-content: center;
    font-size: 28px; font-weight: 800; color: #fff;
    box-shadow: 0 10px 28px rgba(124, 58, 237, 0.35);
  }
  h1 { margin: 0 0 8px; font-size: 20px; font-weight: 700; color: #fff; }
  p { margin: 0 0 22px; font-size: 13px; color: #94a3b8; }
  .spinner {
    width: 28px; height: 28px; margin: 0 auto;
    border: 3px solid rgba(148,163,184,0.2);
    border-top-color: #a78bfa; border-radius: 50%;
    animation: spin 0.9s linear infinite;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>
  <div class="card">
    <div class="badge">SC</div>
    <h1>StreamCut Studio 2.1</h1>
    <p>${statusText}</p>
    <div class="spinner"></div>
  </div>
</body>
</html>`)}`;
}

function buildErrorHtml(message, logTail) {
  const escapedMsg = message.replace(/</g, "&lt;").replace(/>/g, "&gt;");
  const escapedLog = logTail.replace(/</g, "&lt;").replace(/>/g, "&gt;");
  return `data:text/html;charset=utf-8,${encodeURIComponent(`<!doctype html>
<html>
<head>
<meta charset="utf-8" />
<title>StreamCut Studio — Startup Error</title>
<style>
  html, body {
    margin: 0; padding: 24px; height: 100%; box-sizing: border-box;
    background: #090b10; color: #e2e8f0;
    font-family: "Segoe UI", -apple-system, sans-serif;
    display: flex; align-items: center; justify-content: center;
  }
  .card {
    width: 100%; max-width: 680px; padding: 28px;
    border-radius: 16px; border: 1px solid rgba(244, 63, 94, 0.35);
    background: #0e121b;
  }
  h1 { margin: 0 0 8px; font-size: 18px; color: #fda4af; }
  p { margin: 0 0 14px; font-size: 13px; color: #cbd5e1; line-height: 1.5; }
  pre {
    background: #05070b; border: 1px solid #1e293b; border-radius: 8px;
    padding: 12px; font-size: 11px; color: #94a3b8; max-height: 220px;
    overflow: auto; white-space: pre-wrap; word-break: break-word;
  }
</style>
</head>
<body>
  <div class="card">
    <h1>StreamCut Studio could not start its local engine</h1>
    <p>${escapedMsg}</p>
    <pre>${escapedLog}</pre>
  </div>
</body>
</html>`)}`;
}

async function startBackend(paths) {
  backendPort = await findAvailablePort(8000);
  const logPath = path.join(paths.dataDir, "logs", "backend.log");

  if (!fs.existsSync(paths.backendExe)) {
    throw new Error(`Bundled backend executable was not found at ${paths.backendExe}`);
  }

  const env = {
    ...process.env,
    STREAMCUT_DESKTOP: "1",
    STREAMCUT_PORT: String(backendPort),
    STREAMCUT_DATA_DIR: paths.dataDir,
    STREAMCUT_RESOURCES_DIR: paths.resourcesDir,
    STREAMCUT_FRONTEND_DIR: paths.frontendDir,
  };
  if (paths.isPortable) {
    env.STREAMCUT_PORTABLE = "1";
    if (!env.HF_HOME) {
      env.HF_HOME = path.join(paths.dataDir, "models", "huggingface");
    }
  }

  const logFd = fs.openSync(logPath, "a");
  let earlyExitCode = null;

  backendProc = spawn(paths.backendExe, [], {
    cwd: paths.dataDir,
    env,
    windowsHide: true,
    detached: false,
    stdio: ["ignore", logFd, logFd],
  });

  backendProc.once("exit", (code) => {
    earlyExitCode = code;
    try {
      fs.closeSync(logFd);
    } catch {
      // ignore
    }
  });

  const deadline = Date.now() + 45000;
  while (Date.now() < deadline) {
    if (earlyExitCode !== null) {
      throw new Error(
        `Local backend exited unexpectedly (code ${earlyExitCode}). Check ${logPath}.`
      );
    }
    const ok = await checkHealth(backendPort);
    if (ok) return;
    await new Promise((r) => setTimeout(r, 250));
  }

  throw new Error(
    `Timed out waiting for StreamCut backend on port ${backendPort}. Check ${logPath}.`
  );
}

function stopBackendGracefully() {
  return new Promise((resolve) => {
    if (!backendProc || backendProc.killed || backendProc.exitCode !== null) {
      resolve();
      return;
    }

    const pid = backendProc.pid;
    let finished = false;
    const finish = () => {
      if (!finished) {
        finished = true;
        resolve();
      }
    };

    backendProc.once("exit", finish);

    // Request graceful shutdown via loopback endpoint
    try {
      const req = http.request(
        {
          hostname: "127.0.0.1",
          port: backendPort,
          path: "/api/desktop/shutdown",
          method: "POST",
          headers: { "X-StreamCut-Client": "studio" },
          timeout: 1200,
        },
        (res) => {
          res.resume();
        }
      );
      req.on("error", () => {});
      req.end();
    } catch {
      // ignore
    }

    setTimeout(() => {
      if (finished) return;
      if (process.platform === "win32" && pid) {
        execFile(
          "taskkill",
          ["/PID", String(pid), "/T", "/F"],
          { windowsHide: true },
          () => finish()
        );
      } else {
        try {
          backendProc.kill("SIGKILL");
        } catch {
          // ignore
        }
        finish();
      }
    }, 1400);
  });
}

function buildMenu(paths) {
  const template = [
    {
      label: "File",
      submenu: [
        {
          label: "Open Exports Folder",
          click: () => {
            const exportsDir = path.join(paths.dataDir, "storage", "outputs");
            fs.mkdirSync(exportsDir, { recursive: true });
            void shell.openPath(exportsDir);
          },
        },
        {
          label: "Open App Data & Logs Folder",
          click: () => {
            void shell.openPath(paths.dataDir);
          },
        },
        { type: "separator" },
        { role: "quit", label: "Exit StreamCut Studio" },
      ],
    },
    {
      label: "Edit",
      submenu: [
        { role: "undo" },
        { role: "redo" },
        { type: "separator" },
        { role: "cut" },
        { role: "copy" },
        { role: "paste" },
        { role: "selectAll" },
      ],
    },
    {
      label: "View",
      submenu: [
        { role: "reload" },
        { role: "forceReload" },
        { role: "toggleDevTools" },
        { type: "separator" },
        { role: "resetZoom" },
        { role: "zoomIn" },
        { role: "zoomOut" },
        { type: "separator" },
        { role: "togglefullscreen" },
      ],
    },
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
}

function createWindow(paths) {
  const iconPath = path.resolve(__dirname, "..", "assets", "icon.ico");
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 920,
    minWidth: 1080,
    minHeight: 720,
    title: "StreamCut Studio",
    backgroundColor: "#090b10",
    icon: fs.existsSync(iconPath) ? iconPath : undefined,
    autoHideMenuBar: true,
    show: false,
    webPreferences: {
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.once("ready-to-show", () => {
    if (mainWindow) mainWindow.show();
  });

  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    if (url.startsWith("https://") || url.startsWith("http://")) {
      const parsed = new URL(url);
      if (parsed.hostname !== "127.0.0.1" && parsed.hostname !== "localhost") {
        void shell.openExternal(url);
        return { action: "deny" };
      }
    }
    return { action: "allow" };
  });

  mainWindow.webContents.on("will-navigate", (event, targetUrl) => {
    const allowedPrefix = `http://127.0.0.1:${backendPort}`;
    if (!targetUrl.startsWith(allowedPrefix) && !targetUrl.startsWith("data:")) {
      event.preventDefault();
      if (targetUrl.startsWith("https://") || targetUrl.startsWith("http://")) {
        void shell.openExternal(targetUrl);
      }
    }
  });

  mainWindow.on("closed", () => {
    mainWindow = null;
  });

  void mainWindow.loadURL(buildLoadingHtml());
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  app.whenReady().then(async () => {
    if (process.platform === "win32") {
      app.setAppUserModelId("com.anshumanpattanayak.streamcutstudio");
    }
    const paths = resolvePaths();
    activeDataDir = paths.dataDir;
    buildMenu(paths);
    createWindow(paths);

    try {
      await startBackend(paths);
      if (mainWindow) {
        await mainWindow.loadURL(`http://127.0.0.1:${backendPort}/`);
      }
    } catch (err) {
      const logTail = readLogTail(path.join(paths.dataDir, "logs", "backend.log"));
      const msg = err instanceof Error ? err.message : String(err);
      if (mainWindow) {
        await mainWindow.loadURL(buildErrorHtml(msg, logTail));
      } else {
        dialog.showErrorBox("StreamCut Studio Startup Error", `${msg}\n\n${logTail}`);
      }
    }
  });

  app.on("before-quit", async (event) => {
    if (isQuitting) return;
    isQuitting = true;
    event.preventDefault();
    await stopBackendGracefully();
    app.exit(0);
  });

  app.on("window-all-closed", () => {
    app.quit();
  });
}
