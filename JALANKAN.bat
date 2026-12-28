@echo off
cd /d "%~dp0"
title IOH Growth Studio
set PY=python
where python >nul 2>nul || set PY=py
%PY% --version >nul 2>nul || (echo Python belum terpasang. Unduh dari python.org, centang "Add python.exe to PATH", lalu coba lagi. & pause & exit /b)
if not exist ".venv\Scripts\python.exe" (
  echo Menyiapkan untuk pertama kali. Butuh internet dan beberapa menit...
  %PY% -m venv .venv
)
if not exist ".venv\siap.txt" (
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || (echo Pemasangan gagal. Periksa koneksi internet lalu jalankan lagi. & pause & exit /b)
  echo ok> ".venv\siap.txt"
)
".venv\Scripts\python.exe" -m streamlit run app.py
pause
