#!/bin/bash
# ============================================================
#  BACKUP OTOMATIS DATABASE PeTIK Izin (Linux / Server)
# ============================================================
#  Cara pakai:
#    chmod +x backup_database.sh
#    ./backup_database.sh
#  Jadwalkan otomatis dengan cron (lihat PANDUAN_BACKUP.md)
# ============================================================

# --- Konfigurasi (sesuaikan dengan server Anda) ---
DB_NAME="petik_jombang"
DB_USER="root"
DB_PORT="3307"          # port MySQL di server (3307 sesuai server Anda)
DB_HOST="127.0.0.1"
BACKUP_DIR="/root/paket_petik/backup_database"

# --- Buat folder backup jika belum ada ---
mkdir -p "$BACKUP_DIR"

# --- Nama file dengan tanggal & jam ---
TIMESTAMP=$(date +%Y%m%d_%H%M%S)
FILE="$BACKUP_DIR/petik_jombang_$TIMESTAMP.sql"

# --- Jalankan mysqldump (tanpa password, sesuai server Anda) ---
echo "Membuat backup database $DB_NAME..."
mysqldump -u "$DB_USER" -P "$DB_PORT" -h "$DB_HOST" "$DB_NAME" > "$FILE"

if [ $? -eq 0 ]; then
  # kompres agar hemat ruang
  gzip "$FILE"
  echo "BACKUP BERHASIL: $FILE.gz"
else
  echo "BACKUP GAGAL. Periksa koneksi database."
  exit 1
fi

# --- Hapus backup lebih lama dari 30 hari ---
find "$BACKUP_DIR" -name "*.sql.gz" -type f -mtime +30 -delete

echo "Selesai."
