@echo off
chcp 65001 >nul
cd /d "%~dp0"
set "ISOM_NODE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
if not exist "%ISOM_NODE%" set "ISOM_NODE=node.exe"
if not exist "node_modules\react\package.json" goto :install
if not exist "node_modules\playwright-core\package.json" goto :install
goto :build
:install
(
  where npm.cmd >nul 2>nul
  if errorlevel 1 (
    echo Node.js and npm installation is required for a new PC.
    pause
    exit /b 1
  )
  call npm install
  if errorlevel 1 (
    pause
    exit /b 1
  )
)
:build
"%ISOM_NODE%" tools\doctor.cjs
"%ISOM_NODE%" tools\build.cjs
if errorlevel 1 pause
