@echo off
setlocal
chcp 65001 >nul
pushd "%~dp0"
set "ISOM_NODE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe"
if not exist "%ISOM_NODE%" set "ISOM_NODE=node.exe"
"%ISOM_NODE%" tools\start.cjs
if errorlevel 1 (
  echo Desktop mode unavailable. Starting browser mode.
  call "%~dp0Start-Isom-Studio-Web.cmd"
)
popd
