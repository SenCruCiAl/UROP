@echo off
rem Puts the accounts and simulations in the free online database. Safe to run again after every new simulation version.
cd /d "%~dp0backend"
".venv\Scripts\python.exe" -m scripts.publish_cloud
echo.
pause
