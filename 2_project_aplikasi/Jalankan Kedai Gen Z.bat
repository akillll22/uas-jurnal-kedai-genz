@echo off
title Kedai Gen Z - POS & Smart Bundling
cd /d "%~dp0"
python "%~dp0run_app.py"
if errorlevel 1 (
  echo.
  echo Gagal menjalankan aplikasi. Pastikan Python terpasang di PATH.
  pause
)
