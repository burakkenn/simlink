@echo off
cd /d "%~dp0"
title SimLink
echo SimLink aciliyor: http://127.0.0.1:8602  (kapatmak icin bu pencereyi kapat)
rem open the browser only once the server answers, so the page never comes up empty
start "" /b powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 120; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 http://127.0.0.1:8602/api/health | Out-Null; Start-Process http://127.0.0.1:8602; break } catch { Start-Sleep -Milliseconds 500 } }"
".venv\Scripts\python.exe" -m uvicorn webapi.main:app --host 127.0.0.1 --port 8602
