@echo off
setlocal
chcp 65001 >nul
set PYTHONUTF8=1
pushd "%~dp0"
set "ISOM_LAUNCH_PY="
if defined ISOM_PYTHON if exist "%ISOM_PYTHON%" set "ISOM_LAUNCH_PY=%ISOM_PYTHON%"
if not defined ISOM_LAUNCH_PY if exist "%~dp0sidecar\vendor\python\python.exe" set "ISOM_LAUNCH_PY=%~dp0sidecar\vendor\python\python.exe"
if not defined ISOM_LAUNCH_PY if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" set "ISOM_LAUNCH_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if not defined ISOM_LAUNCH_PY if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "ISOM_LAUNCH_PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined ISOM_LAUNCH_PY (
  where py.exe >nul 2>nul
  if not errorlevel 1 set "ISOM_LAUNCH_PY=py.exe"
)
if not defined ISOM_LAUNCH_PY (
  where python.exe >nul 2>nul
  if not errorlevel 1 set "ISOM_LAUNCH_PY=python.exe"
)
if not defined ISOM_LAUNCH_PY (
  echo Python runtime not found. Use the portable Isom Studio folder or install Python 3.12.
  pause
  popd
  exit /b 1
)
"%ISOM_LAUNCH_PY%" "%~dp0tools\launch_web.py" %*
set "ISOM_EXIT=%ERRORLEVEL%"
popd
if not "%ISOM_EXIT%"=="0" pause
exit /b %ISOM_EXIT%
