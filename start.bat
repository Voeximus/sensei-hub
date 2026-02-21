@echo off
title SENSEI Hub
cd /d "%~dp0"
echo Starting SENSEI Hub...
echo.

:: Open the Courtyard in the browser after a short delay for the server to start
start "" cmd /c "ping -n 2 127.0.0.1 >nul && start http://localhost:8080/hub/courtyard.html"

:: Run the server (this blocks until Ctrl+C)
py save_server.py 2>nul || python save_server.py
pause
