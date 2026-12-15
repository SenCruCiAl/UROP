@echo off
rem SurgiFlow desktop app launcher: the app that can actually START simulations (installs signed packages, runs the
rem Unity player). Needs Docker Desktop (backend on port 8010) and the Unity player build:
rem   Simulations\unity\SurgiFlowDST\Builds\Runtime\SurgiFlowRuntime.exe
rem The browser-only "SurgiFlow Web App.cmd" can browse the demos but never launch them.
cd /d "%~dp0"
docker info >nul 2>&1 || (
  echo Starting Docker Desktop...
  start "" "C:\Program Files\Docker\Docker\Docker Desktop.exe"
)
set n=0
:docker
docker info >nul 2>&1 && goto backend
set /a n+=1
if %n% geq 120 (echo Docker did not start in 2 minutes. & pause & exit /b 1)
timeout /t 1 /nobreak >nul
goto docker
:backend
pushd backend
docker compose up -d || (popd & echo Backend failed to start. & pause & exit /b 1)
popd
if not exist "..\Simulations\unity\SurgiFlowDST\Builds\Runtime\SurgiFlowRuntime.exe" echo WARNING: Unity player not built yet; Start will fail its readiness check.
start "" "app-core\node_modules\electron\dist\electron.exe" --user-data-dir="%~dp0app-core\.userdata" "app-core\shell\main.mjs"
