@echo off
cd /d "%~dp0"
title SimLink
echo SimLink aciliyor: http://127.0.0.1:8602  (kapatmak icin bu pencereyi kapat)
start "" http://127.0.0.1:8602
".venv\Scripts\python.exe" -m uvicorn webapi.main:app --host 127.0.0.1 --port 8602
