@echo off
rem Gera dist\Claude Switcher\Claude Switcher.exe
cd /d "%~dp0"
.venv\Scripts\python -m PyInstaller --noconfirm --clean --windowed --onedir --name "Claude Switcher" --icon "%~dp0assets\icon.ico" --add-data "%~dp0assets\app_settings;assets\app_settings" --collect-data imgui_bundle --specpath build --exclude-module tkinter app.py
