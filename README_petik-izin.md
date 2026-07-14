# PeTIK Izin — Sistem Perizinan Keluar-Masuk

Aplikasi web untuk mengelola perizinan keluar-masuk di lingkungan pondok/asrama pendidikan. Menggantikan pencatatan izin manual dengan alur digital yang tercatat, terverifikasi, dan dapat diaudit — dari pengajuan oleh santri, persetujuan oleh pembina, hingga verifikasi di pos keamanan.

> 🔗 **Demo langsung:** http://202.10.34.60:9091/login

## Fitur Utama

- **Empat peran pengguna** — Admin, Santri, Asatidz (pembina), dan Satpam, masing-masing dengan dashboard dan hak akses sendiri
- **Alur persetujuan izin** — santri mengajukan izin, pembina menyetujui/menolak, satpam memverifikasi saat keluar-masuk
- **Notifikasi real-time untuk pembina** — badge lonceng, suara notifikasi (Web Audio), dan Browser Notification API dengan polling berkala
- **Kode izin unik** — kode yang dapat disalin sekali klik untuk verifikasi cepat di pos keamanan
- **Mini-statistik satpam** — ringkasan lalu lintas keluar-masuk langsung di dashboard pos
- **Ekspor laporan Excel** — rekap perizinan siap diolah untuk pelaporan
- **Antarmuka mobile-first** — dioptimalkan untuk penggunaan di ponsel (ukuran font anti-zoom iOS, tombol ramah sentuhan)
- **Loading skeleton & notifikasi toast** — pengalaman pengguna yang responsif

## Teknologi

| Komponen | Teknologi |
|---|---|
| Backend | Python 3, Flask |
| Database | MySQL |
| Frontend | HTML, CSS, JavaScript |
| Production server | Waitress |
| Deployment | Debian 12, systemd |

## Instalasi & Menjalankan Lokal

```bash
# 1. Clone repositori
git clone https://github.com/idooo-kasep/petik-izin.git
cd petik-izin

# 2. Buat virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # Linux/macOS

# 3. Install dependensi
pip install -r requirements.txt

# 4. Siapkan database
#    Buat database MySQL, lalu impor struktur:
mysql -u root -p nama_database < database/schema.sql

# 5. Konfigurasi
#    Salin .env.example menjadi .env dan sesuaikan kredensial database & SECRET_KEY

# 6. Jalankan
python app.py
# Aplikasi tersedia di http://localhost:5000
```

## Deployment Produksi (Debian + systemd)

Aplikasi dijalankan sebagai layanan systemd menggunakan Waitress agar aktif permanen dan otomatis hidup kembali setelah reboot:

```ini
[Unit]
Description=PeTIK Izin
After=network.target mysql.service

[Service]
WorkingDirectory=/path/ke/petik-izin
ExecStart=/path/ke/venv/bin/waitress-serve --host=0.0.0.0 --port=9091 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable petik-izin
sudo systemctl start petik-izin
```

## Akun Demo

| Peran | Username | Password |
|---|---|---|
| Admin | _isi sesuai seed_ | _isi sesuai seed_ |
| Santri | _isi sesuai seed_ | _isi sesuai seed_ |

> ⚠️ Data pada demo langsung adalah data uji. Struktur database disertakan tanpa data pribadi.

## Lisensi

Dikembangkan oleh [Ridho Firdaus Lubis](https://github.com/idooo-kasep). Silakan gunakan sebagai referensi pembelajaran.
