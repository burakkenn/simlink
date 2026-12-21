@echo off
cd /d "%~dp0"
title MaterialFit
echo MaterialFit aciliyor... (kapatmak icin bu pencereyi kapat)
echo MaterialFit is starting... (close this window to stop it)
echo Adres / Address: http://127.0.0.1:8502
start "" cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8502"
".venv\Scripts\python.exe" -m uvicorn server.main:app --host 127.0.0.1 --port 8502
