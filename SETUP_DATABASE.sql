-- ============================================================
-- PeTIK JOMBANG — Sistem Perizinan Keluar Masuk Pondok
-- SETUP DATABASE (BERSIH) — Versi 3.0
-- ============================================================
-- CARA PAKAI:
--   1. Buka phpMyAdmin
--   2. Klik tab "SQL"
--   3. Paste SELURUH isi file ini, klik "Go"
--   4. Selesai. Semua password = petik123 (terverifikasi)
-- ============================================================

CREATE DATABASE IF NOT EXISTS petik_jombang
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE petik_jombang;

-- Fresh install: hapus tabel lama
DROP TABLE IF EXISTS log_aktivitas;
DROP TABLE IF EXISTS perizinan;
DROP TABLE IF EXISTS users;

-- ============================================================
-- TABEL USERS
-- ============================================================
CREATE TABLE users (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    nama        VARCHAR(100)  NOT NULL,
    username    VARCHAR(50)   UNIQUE NOT NULL,
    password    VARCHAR(255)  NOT NULL,
    role        ENUM('admin','mahasantri','asatidz','satpam') NOT NULL,
    nis_nip     VARCHAR(30)   DEFAULT NULL,
    kamar       VARCHAR(30)   DEFAULT NULL,
    no_hp       VARCHAR(20)   DEFAULT NULL,
    foto        VARCHAR(255)  DEFAULT NULL,
    aktif       TINYINT(1)    NOT NULL DEFAULT 1,
    created_at  TIMESTAMP     DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABEL PERIZINAN
-- ============================================================
CREATE TABLE perizinan (
    id                   INT AUTO_INCREMENT PRIMARY KEY,
    kode_izin            VARCHAR(25) UNIQUE NOT NULL,
    mahasantri_id        INT NOT NULL,
    asatidz_id           INT DEFAULT NULL,
    tujuan               VARCHAR(255) NOT NULL,
    keperluan            TEXT NOT NULL,
    tanggal_keluar       DATE NOT NULL,
    jam_keluar           TIME NOT NULL,
    tanggal_kembali      DATE NOT NULL,
    jam_kembali          TIME NOT NULL,
    status               ENUM('menunggu','disetujui','ditolak','sudah_kembali') DEFAULT 'menunggu',
    catatan_asatidz      TEXT DEFAULT NULL,
    waktu_keluar_aktual  DATETIME DEFAULT NULL,
    waktu_kembali_aktual DATETIME DEFAULT NULL,
    qr_token             VARCHAR(100) UNIQUE,
    created_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at           TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (mahasantri_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (asatidz_id)    REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- TABEL LOG AKTIVITAS
-- ============================================================
CREATE TABLE log_aktivitas (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    user_id     INT DEFAULT NULL,
    aksi        VARCHAR(100),
    keterangan  TEXT,
    ip_address  VARCHAR(45),
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ============================================================
-- DATA AWAL
-- Password SEMUA akun: petik123
-- Hash di bawah sudah di-generate & diverifikasi (bcrypt, cost 12)
-- ============================================================
INSERT INTO users (nama, username, password, role, nis_nip, kamar, no_hp, aktif) VALUES
('Administrator',       'admin',    '$2b$12$WTAzf7xBJwzO9t2cYaokNOfjdpQkt7AwHPx19Uz7LsoZRlFobTMFm', 'admin',      'ADM-001', NULL,          '081200000000', 1),
('Ustadz Ahmad Fauzi',  'asatidz1', '$2b$12$O6HNrFLaaVRKCKEOivP4x.35LMs7rKfnnMRpxoYzVaqdAqtwT7/8i', 'asatidz',    'ATZ-001', NULL,          '081234567890', 1),
('Ustadz Fauzi Rahmat', 'ufauzi',   '$2b$12$KDzx3V1ckwAw.qJyQJPpRebzbZhbq.7.yzDs5dRPwUY0b32rOvn2O', 'asatidz',    'ATZ-002', NULL,          '081234567891', 1),
('Muhammad Rizki',      'mrizki',   '$2b$12$Utz5wv3ulWEUI54Eatp.n.Se3TX6LLF.5ApR5Hj4X7OM4V6YXAcn.', 'mahasantri', 'MHS-001', 'Al-Fatih 1A', '081234567892', 1),
('Ahmad Baharuddin',    'abahar',   '$2b$12$PeQolVW7SxHroIOJg6TN1OyxzNGGnCpVdQle9CDV/CHfdkRSnMHhm', 'mahasantri', 'MHS-002', 'Al-Fatih 2B', '081234567893', 1),
('Budi Santoso',        'satpam1',  '$2b$12$MNlmh6pFSUeQz5q7XpXtRO4LD22QCEXcCd0nRorAiEWPr0sfLv1.6', 'satpam',     'STP-001', NULL,          '081234567894', 1);

-- ============================================================
-- VERIFIKASI
-- ============================================================
SELECT username, nama, role,
       CASE aktif WHEN 1 THEN 'Aktif' ELSE 'Non-aktif' END AS status,
       CHAR_LENGTH(password) AS panjang_hash
FROM users ORDER BY role;
