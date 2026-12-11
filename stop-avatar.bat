@echo off
title Stop 3D Avatar
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop-avatar.ps1"
pause
