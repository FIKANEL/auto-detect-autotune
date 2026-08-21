@echo off
echo ============================================
echo   Auto-Detect Autotune Tool - Installer
echo ============================================
echo.
echo Mengecek Python...
python --version
if errorlevel 1 (
    echo.
    echo [GAGAL] Python belum terinstall.
    echo Silakan install Python dari https://www.python.org/downloads/
    echo PENTING: saat install, centang "Add Python to PATH"
    pause
    exit /b 1
)

echo.
echo Menginstall dependency yang dibutuhkan (librosa, soundfile, numpy, scipy)...
python -m pip install -r requirements.txt

echo.
echo Mengecek ffmpeg (wajib untuk membaca file .mp3 dan .m4a)...
where ffmpeg >nul 2>nul
if errorlevel 1 (
    echo ffmpeg belum ditemukan. Mencoba install otomatis lewat winget...
    winget install --id Gyan.FFmpeg -e --accept-source-agreements --accept-package-agreements
    where ffmpeg >nul 2>nul
    if errorlevel 1 (
        echo.
        echo [PERINGATAN] ffmpeg belum terpasang otomatis.
        echo File .wav tetap akan bisa diproses, TAPI file .mp3 dan .m4a TIDAK akan bisa dibaca
        echo sampai ffmpeg terinstall.
        echo.
        echo Cara install manual:
        echo   1. Buka https://www.gyan.dev/ffmpeg/builds/ dan download "ffmpeg-release-essentials.zip"
        echo   2. Extract, lalu tambahkan folder "bin" di dalamnya ke PATH Windows
        echo   3. Buka Command Prompt baru, ketik "ffmpeg -version" untuk memastikan sudah terbaca
    ) else (
        echo ffmpeg berhasil terinstall.
    )
) else (
    echo ffmpeg sudah terpasang. OK.
)

echo.
echo ============================================
echo   Instalasi selesai!
echo   Jalankan run_gui.bat untuk membuka aplikasi.
echo ============================================
pause
