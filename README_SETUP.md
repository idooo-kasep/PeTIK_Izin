# PeTIK Jombang — Sistem Perizinan Keluar Masuk Pondok

Versi lengkap dengan 4 role: **Admin, Mahasantri, Asatidz, Satpam**.

---

## 1. Perbaiki Login & Buat Database (WAJIB)

1. Buka **phpMyAdmin** (`http://localhost/phpmyadmin`)
2. Klik tab **SQL**
3. Buka `SETUP_DATABASE.sql`, salin **seluruh isi**, paste, klik **Go**
4. Selesai — database dibuat ulang bersih + semua hash terverifikasi.

> ⚠️ File ini `DROP TABLE` (hapus tabel lama). Backup dulu jika ada data penting.
> Hapus file lama: `database.sql`, `FIX_PASSWORD.sql`, `PERBAIKAN_DATABASE.sql`.

### Akun default
| Nama | Role | Username | Password | Cara masuk |
|------|------|----------|----------|-----------|
| Administrator | Admin | admin | admin123 | Pilih nama → password |
| Ustadz Ahmad Fauzi | Asatidz | asatidz1 | petik123 | Pilih nama → password |
| Ustadz Fauzi Rahmat | Asatidz | ufauzi | petik123 | Pilih nama → password |
| Muhammad Rizki | Mahasantri | mrizki | petik123 | Klik nama (tanpa password) |
| Ahmad Baharuddin | Mahasantri | abahar | petik123 | Klik nama (tanpa password) |
| Budi Santoso | Satpam | satpam1 | petik123 | Klik nama (tanpa password) |

---

## 2. Cara Pakai Tiap Role

**Admin** → kelola daftar Asatidz, Satpam, Mahasantri (tambah/edit/hapus/aktifkan).
Akun yang ditambahkan admin langsung bisa dipakai login.

**Mahasantri** → klik "Ajukan Izin Baru", pilih **asatidz** yang dituju, isi **tujuan** & **keperluan**, atur tanggal/jam. Pantau status di beranda.

**Asatidz** → lihat permohonan masuk, beri catatan (opsional), **Setujui / Tolak**.

**Satpam** → masukkan kode izin → muncul **nama mahasantri** + detail. Catat keluar & catat kembali.

---

## 3. Logo

Sudah terpasang di `static/img/`:
- `logo-ybm.png` — logo asli berwarna (background sudah transparan)
- `logo-ybm-white.png` — versi putih untuk topbar/panel navy (dibuat otomatis)

Logo tampil tanpa kotak background, menyatu dengan desain.

---

## 4. Menjalankan

```bash
pip install flask flask-mysqldb bcrypt qrcode openpyxl
python app.py
```
Buka `http://127.0.0.1:5000` (pastikan XAMPP MySQL START).

---

## Struktur Folder
```
proyek/
├── app.py
├── SETUP_DATABASE.sql
├── templates/
│   ├── login.html
│   ├── admin/        (dashboard.html, users.html)
│   ├── mahasantri/   (dashboard, ajukan_izin, detail_izin)
│   ├── asatidz/      (dashboard, detail_izin)
│   └── satpam/       (dashboard, verify)
└── static/img/       (logo-ybm.png, logo-ybm-white.png)
```

## Keamanan
Login klik-saja (mahasantri & satpam) cocok untuk jaringan lokal pondok. Jika diakses lewat internet, tambahkan PIN. Asatidz & Admin selalu pakai password.
