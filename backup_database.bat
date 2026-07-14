@echo off
REM ============================================================
REM  BACKUP OTOMATIS DATABASE PeTIK Izin (Windows / XAMPP)
REM ============================================================
REM  Cara pakai:
REM  1. Sesuaikan XAMPP_PATH di bawah jika XAMPP Anda beda lokasi
REM  2. Klik dua kali file ini untuk backup manual, ATAU
REM  3. Jadwalkan otomatis (lihat PANDUAN_BACKUP.md)
REM ============================================================

REM --- Konfigurasi (sesuaikan jika perlu) ---
set XAMPP_PATH=C:\xampp
set DB_NAME=petik_jombang
set DB_USER=root
set DB_PASS=
set BACKUP_DIR=%~dp0backup_database

REM --- Buat folder backup jika belum ada ---
if not exist "%BACKUP_DIR%" mkdir "%BACKUP_DIR%"

REM --- Nama file dengan tanggal & jam ---
set TGL=%date:~-4%%date:~3,2%%date:~0,2%
set JAM=%time:~0,2%%time:~3,2%
set JAM=%JAM: =0%
set FILE=%BACKUP_DIR%\petik_jombang_%TGL%_%JAM%.sql

REM --- Jalankan mysqldump ---
echo Membuat backup database %DB_NAME%...
if "%DB_PASS%"=="" (
  "%XAMPP_PATH%\mysql\bin\mysqldump.exe" -u %DB_USER% %DB_NAME% > "%FILE%"
) else (
  "%XAMPP_PATH%\mysql\bin\mysqldump.exe" -u %DB_USER% -p%DB_PASS% %DB_NAME% > "%FILE%"
)

if %errorlevel%==0 (
  echo.
  echo BACKUP BERHASIL: %FILE%
) else (
  echo.
  echo BACKUP GAGAL. Periksa path XAMPP dan nama database.
)

REM --- Hapus backup lebih lama dari 30 hari (opsional) ---
forfiles /p "%BACKUP_DIR%" /m *.sql /d -30 /c "cmd /c del @path" 2>nul

echo.
pause
