# Panduan Backup Otomatis Database PeTIK Izin

Backup penting agar data izin tidak hilang kalau server bermasalah.
Ada dua file backup: `.bat` (Windows/XAMPP) dan `.sh` (Linux/server).

============================================================
A. WINDOWS (XAMPP) — untuk komputer lokal Anda
============================================================

## Backup Manual
Klik dua kali file `backup_database.bat`.
Hasil tersimpan di folder `backup_database/` dengan nama berisi tanggal.

## Backup Otomatis Terjadwal (Task Scheduler)
1. Buka "Task Scheduler" (Penjadwal Tugas) di Windows
2. Klik "Create Basic Task"
3. Nama: "Backup PeTIK Izin"
4. Trigger: pilih "Daily" (harian), atur jam (misal 23:00)
5. Action: "Start a program"
6. Program: arahkan ke file `backup_database.bat` Anda
7. Selesai. Backup akan jalan otomatis tiap hari.

Sebelum pakai, buka `backup_database.bat` dengan Notepad dan pastikan:
- XAMPP_PATH sesuai (default C:\xampp)
- DB_NAME, DB_USER, DB_PASS sesuai konfigurasi Anda

============================================================
B. LINUX (SERVER) — saat sudah hosting
============================================================

## Backup Manual
    chmod +x backup_database.sh
    ./backup_database.sh

Hasil tersimpan di folder backup_database/ (sudah dikompres .gz).

## Backup Otomatis Terjadwal (cron)
1. Buka editor cron:
       crontab -e

2. Tambahkan baris ini di paling bawah (backup tiap hari jam 23:00):
       0 23 * * * /root/paket_petik/backup_database.sh >> /root/paket_petik/backup.log 2>&1

3. Simpan dan keluar. Backup akan jalan otomatis tiap hari.

Cek isi crontab yang aktif:
       crontab -l

============================================================
CATATAN
============================================================
- Kedua script otomatis menghapus backup yang lebih tua dari 30 hari
  agar tidak menumpuk memenuhi disk.
- File backup Linux dikompres (.gz) agar hemat ruang.
- Untuk restore (mengembalikan data dari backup):

  Windows:
     C:\xampp\mysql\bin\mysql.exe -u root petik_jombang < backup_database\namafile.sql

  Linux (dari file .gz):
     gunzip < backup_database/namafile.sql.gz | mysql -u root -P 3307 -h 127.0.0.1 petik_jombang

- SIMPAN salinan backup di tempat lain juga (Google Drive/flashdisk),
  jangan hanya di server yang sama — agar aman kalau server rusak total.
