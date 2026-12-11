@echo off
title Start Avatar Ollama
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-ollama.ps1"
pause
