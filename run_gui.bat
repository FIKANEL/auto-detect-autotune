@echo off
python autotune_gui.py
if errorlevel 1 (
    echo.
    echo Terjadi error. Pastikan sudah menjalankan install.bat terlebih dahulu.
    pause
)
