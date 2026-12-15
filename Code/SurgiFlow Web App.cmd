@echo off
rem SurgiFlow web app launcher: mock data (includes the five Blender demos), no backend or Docker needed.
rem Starts the dev server if it is not already running, then opens the app in its own Edge window.
rem Close the "SurgiFlow web server" window to stop the server.
cd /d "%~dp0"
curl -s -o nul http://localhost:5174 && goto open
start "SurgiFlow web server" /min cmd /c npm --prefix frontend run dev -- --mode mock --port 5174
set n=0
:wait
curl -s -o nul http://localhost:5174 && goto open
set /a n+=1
if %n% geq 60 (echo Server did not start in 60 s; check the "SurgiFlow web server" window. & pause & exit /b 1)
timeout /t 1 /nobreak >nul
goto wait
:open
start "" msedge --app=http://localhost:5174/library
