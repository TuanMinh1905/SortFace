const { app, BrowserWindow, ipcMain, dialog } = require("electron");
const path = require("path");
const { spawn } = require("child_process");
const http = require("http");

let mainWindow = null;
let backendProcess = null;
const BACKEND_PORT = 8765;
const isDev = process.argv.includes("--dev");

function startBackend() {
  const rootDir = path.resolve(__dirname, "..");
  const venvPython = path.join(rootDir, ".venv", "Scripts", "python.exe");
  const pythonCmd = require("fs").existsSync(venvPython) ? venvPython : "python";

  backendProcess = spawn(
    pythonCmd,
    ["-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", String(BACKEND_PORT)],
    {
      cwd: rootDir,
      windowsHide: true,
      stdio: "pipe",
    }
  );

  backendProcess.stdout.on("data", (data) => {
    console.log(`[Backend] ${data.toString().trim()}`);
  });
  backendProcess.stderr.on("data", (data) => {
    console.error(`[Backend] ${data.toString().trim()}`);
  });
}

function waitForBackend(retries = 40) {
  return new Promise((resolve) => {
    const attempt = (left) => {
      const req = http.get(`http://127.0.0.1:${BACKEND_PORT}/api/health`, (res) => {
        if (res.statusCode === 200) {
          resolve(true);
        } else if (left > 0) {
          setTimeout(() => attempt(left - 1), 250);
        } else {
          resolve(false);
        }
      });
      req.on("error", () => {
        if (left > 0) {
          setTimeout(() => attempt(left - 1), 250);
        } else {
          resolve(false);
        }
      });
    };
    attempt(retries);
  });
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1380,
    height: 860,
    minWidth: 720,
    minHeight: 540,
    backgroundColor: "#0f1117",
    title: "SortFace - Gom nhom anh va video theo khuon mat",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  mainWindow.setMenuBarVisibility(false);

  if (isDev) {
    mainWindow.loadURL("http://localhost:5173");
  } else {
    const indexPath = path.join(__dirname, "..", "frontend", "dist", "index.html");
    mainWindow.loadFile(indexPath);
  }

  mainWindow.on("closed", () => {
    mainWindow = null;
  });
}

ipcMain.handle("dialog:selectFolder", async () => {
  const result = await dialog.showOpenDialog(mainWindow, {
    properties: ["openDirectory"],
    title: "Chon thu muc chua anh va video",
  });
  if (result.canceled || !result.filePaths.length) {
    return null;
  }
  return result.filePaths[0];
});

app.whenReady().then(async () => {
  startBackend();
  await waitForBackend();
  createWindow();

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  if (backendProcess) {
    backendProcess.kill();
    backendProcess = null;
  }
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", () => {
  if (backendProcess) {
    backendProcess.kill();
    backendProcess = null;
  }
});

