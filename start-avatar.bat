@echo off
title Start 3D Avatar
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-avatar.ps1"
pause
