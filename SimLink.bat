@echo off
cd /d "%~dp0"
title SimLink
echo SimLink aciliyor... (kapatmak icin bu pencereyi kapat)
".venv\Scripts\streamlit.exe" run app.py --server.port 8602 --server.address 127.0.0.1 --browser.gatherUsageStats false
