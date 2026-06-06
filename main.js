const { app, BrowserWindow } = require('electron');
const path = require('path');
const { exec } = require('child_process');

let mainWindow;
let flaskProcess;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      nodeIntegration: false,
      contextIsolation: true
    }
  });

  // Chargement de l'URL locale servie par Flask
  mainWindow.loadURL('http://127.0.0.1:5000');

  mainWindow.on('closed', function () {
    mainWindow = null;
  });
}

app.on('ready', () => {
  // Lancer automatiquement le serveur Python Flask en arrière-plan
  flaskProcess = exec('venv\\Scripts\\python ai_studio_code.py', (err, stdout, stderr) => {
    if (err) {
      console.error(`Impossible de démarrer Flask: ${err}`);
      return;
    }
  });

  // Temporisation légère pour s'assurer que le port 5000 est actif avant d'ouvrir la fenêtre
  setTimeout(createWindow, 2000);
});

app.on('window-all-closed', () => {
  if (process.platform !== 'darwin') {
    // Tuer le processus Flask lorsque la fenêtre d'Electron est fermée
    if (flaskProcess) flaskProcess.kill();
    app.quit();
  }
});