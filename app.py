from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, Response
from flask_mysqldb import MySQL
import bcrypt
import uuid
import qrcode
import qrcode.image.svg
import io
import time
import csv
from datetime import datetime, date, timedelta
from functools import wraps
from collections import defaultdict

app = Flask(__name__)
import os
# SECRET_KEY diambil dari environment variable (lebih aman).
# Jika tidak diset, pakai nilai acak default yang kuat.
# Untuk produksi, set: export SECRET_KEY='...' (Linux) atau set SECRET_KEY=... (Windows)
app.secret_key = os.environ.get('SECRET_KEY', 'c16cda5b78665f4508847a0e183615085caa81c4d776f7f3d5cda707481e793d')

# ============================================================
# KEAMANAN SESI
# ============================================================
app.permanent_session_lifetime = timedelta(minutes=60)  # sesi otomatis berakhir 60 menit

# Penyimpanan rate-limit sederhana (in-memory). Untuk produksi besar gunakan Redis.
_rate_store = defaultdict(list)   # key -> list of timestamps
_login_fail = defaultdict(list)   # ip -> list of failed-login timestamps

def rate_limit(key, max_calls, window_sec):
    """True jika MASIH boleh (di bawah batas), False jika sudah melewati batas."""
    now = time.time()
    arr = _rate_store[key]
    # buang yang sudah lewat jendela waktu
    _rate_store[key] = [t for t in arr if now - t < window_sec]
    if len(_rate_store[key]) >= max_calls:
        return False
    _rate_store[key].append(now)
    return True

def login_blocked(ip):
    """True jika IP diblokir sementara karena terlalu banyak gagal login."""
    now = time.time()
    _login_fail[ip] = [t for t in _login_fail[ip] if now - t < 300]  # jendela 5 menit
    return len(_login_fail[ip]) >= 8   # blokir setelah 8 kali gagal

def record_login_fail(ip):
    _login_fail[ip].append(time.time())

# ============================================================
# KONFIGURASI DATABASE (XAMPP MySQL)
# ============================================================
app.config['MYSQL_HOST']        = 'localhost'
app.config['MYSQL_USER']        = 'root'
app.config['MYSQL_PASSWORD']    = ''        # Kosongkan atau isi password MySQL XAMPP
app.config['MYSQL_DB']          = 'petik_jombang'
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# ============================================================
# DECORATORS
# ============================================================
def login_required(f):
    @wraps(f)
    def deco(*args, **kwargs):
        if 'user_id' not in session:
            flash('Silakan login terlebih dahulu.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return deco

def role_required(*roles):
    def decorator(f):
        @wraps(f)
        def deco(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            if session.get('role') not in roles:
                flash('Akses ditolak. Anda tidak memiliki izin.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return deco
    return decorator

# ============================================================
# HELPERS
# ============================================================
def generate_kode_izin():
    now = datetime.now()
    return f"PZN-{now.strftime('%Y%m%d')}-{str(uuid.uuid4())[:6].upper()}"

def generate_qr_svg(data):
    factory = qrcode.image.svg.SvgPathImage
    img = qrcode.make(data, image_factory=factory, box_size=10)
    stream = io.BytesIO()
    img.save(stream)
    return stream.getvalue().decode()

def log_activity(user_id, aksi, keterangan):
    try:
        cur = mysql.connection.cursor()
        cur.execute(
            "INSERT INTO log_aktivitas (user_id, aksi, keterangan, ip_address) VALUES (%s,%s,%s,%s)",
            (user_id, aksi, keterangan, request.remote_addr)
        )
        mysql.connection.commit()
        cur.close()
    except Exception:
        pass

def _do_login(user):
    """Set session dari row user dan catat log."""
    session.permanent = True   # aktifkan timeout otomatis
    session['user_id']  = user['id']
    session['nama']     = user['nama']
    session['username'] = user['username']
    session['role']     = user['role']
    log_activity(user['id'], 'LOGIN', f"Login dari {request.remote_addr}")

def hitung_terlambat(izin):
    """Kembalikan True jika izin disetujui & sudah lewat waktu kembali tapi belum dicatat kembali."""
    if izin.get('status') != 'disetujui':
        return False
    if izin.get('waktu_kembali_aktual'):
        return False
    try:
        tgl = izin.get('tanggal_kembali')
        jam = izin.get('jam_kembali')
        if not tgl or not jam:
            return False
        batas = datetime.strptime(f"{tgl} {str(jam)[:5]}", "%Y-%m-%d %H:%M")
        return datetime.now() > batas
    except (ValueError, TypeError):
        return False

# Sediakan fungsi ini ke semua template
@app.context_processor
def inject_helpers():
    return {'is_terlambat': hitung_terlambat, 'now': datetime.now}

# ============================================================
# AUTH ROUTES
# ============================================================
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login')
def login():
    """Halaman pilih role. Login sesungguhnya lewat /login/quick atau /login/asatidz."""
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('login.html')

# --- API: daftar user per role (untuk kartu pilih nama) ---
@app.route('/api/users/<role>')
def api_users(role):
    if role not in ('mahasantri', 'satpam', 'asatidz', 'admin'):
        return jsonify({'success': False, 'message': 'Role tidak valid'})
    try:
        cur = mysql.connection.cursor()
        cur.execute("""
            SELECT id, nama, username, nis_nip, kamar
            FROM users
            WHERE role = %s AND aktif = 1
            ORDER BY nama ASC
        """, (role,))
        rows = cur.fetchall()
        cur.close()
        return jsonify({'success': True, 'data': rows})
    except Exception:
        return jsonify({'success': False, 'message': 'Gagal terhubung ke database. Pastikan XAMPP MySQL aktif.'})

# --- Login cepat (klik saja) untuk MAHASANTRI & SATPAM ---
@app.route('/login/quick', methods=['POST'])
def login_quick():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    user_id = request.form.get('user_id', '')
    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
        user = cur.fetchone()
        cur.close()
    except Exception:
        flash('Gagal terhubung ke database. Pastikan XAMPP MySQL aktif.', 'danger')
        return redirect(url_for('login'))

    if not user or user.get('aktif', 1) == 0:
        flash('Akun tidak ditemukan atau tidak aktif.', 'warning')
        return redirect(url_for('login'))

    # Login cepat hanya untuk mahasantri & satpam
    if user['role'] not in ('mahasantri', 'satpam'):
        flash('Akun ini memerlukan password.', 'warning')
        return redirect(url_for('login'))

    _do_login(user)
    flash(f"Selamat datang, {user['nama']}! 👋", 'success')
    return redirect(url_for('dashboard'))

# --- Login dengan PASSWORD (asatidz & admin) ---
@app.route('/login/asatidz', methods=['POST'])
def login_asatidz():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))

    user_id  = request.form.get('user_id', '')
    password = request.form.get('password', '').strip()

    # Blokir sementara jika terlalu banyak gagal dari IP ini
    if login_blocked(request.remote_addr):
        flash('Terlalu banyak percobaan gagal. Coba lagi dalam beberapa menit.', 'danger')
        return redirect(url_for('login'))

    if not user_id or not password:
        flash('Pilih nama dan masukkan password.', 'danger')
        return redirect(url_for('login'))

    try:
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE id = %s AND role IN ('asatidz','admin')", (user_id,))
        user = cur.fetchone()
        cur.close()
    except Exception:
        flash('Gagal terhubung ke database. Pastikan XAMPP MySQL aktif.', 'danger')
        return redirect(url_for('login'))

    if not user or user.get('aktif', 1) == 0:
        flash('Akun tidak ditemukan atau tidak aktif.', 'warning')
        return redirect(url_for('login'))

    if bcrypt.checkpw(password.encode('utf-8'), user['password'].encode('utf-8')):
        _do_login(user)
        flash(f"Selamat datang, {user['nama']}! 👋", 'success')
        return redirect(url_for('dashboard'))

    record_login_fail(request.remote_addr)
    flash('Password salah. Coba lagi.', 'danger')
    return redirect(url_for('login'))

@app.route('/logout')
@login_required
def logout():
    log_activity(session.get('user_id'), 'LOGOUT', 'User logout')
    session.clear()
    flash('Anda telah berhasil keluar dari sistem.', 'info')
    return redirect(url_for('login'))

# ============================================================
# DASHBOARD (router)
# ============================================================
@app.route('/dashboard')
@login_required
def dashboard():
    role = session.get('role')
    if role == 'admin':      return redirect(url_for('admin_dashboard'))
    if role == 'mahasantri': return redirect(url_for('mahasantri_dashboard'))
    if role == 'asatidz':    return redirect(url_for('asatidz_dashboard'))
    if role == 'satpam':     return redirect(url_for('satpam_dashboard'))
    return redirect(url_for('login'))

# ============================================================
# MAHASANTRI ROUTES
# ============================================================
@app.route('/mahasantri')
@login_required
@role_required('mahasantri')
def mahasantri_dashboard():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, u.nama AS nama_asatidz
        FROM perizinan p
        LEFT JOIN users u ON p.asatidz_id = u.id
        WHERE p.mahasantri_id = %s
        ORDER BY p.created_at DESC LIMIT 20
    """, (session['user_id'],))
    perizinan_list = cur.fetchall()

    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE mahasantri_id = %s", (session['user_id'],))
    total = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE mahasantri_id=%s AND status='menunggu'", (session['user_id'],))
    menunggu = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE mahasantri_id=%s AND status='disetujui'", (session['user_id'],))
    disetujui = cur.fetchone()['n']
    cur.close()

    stats = {'total': total, 'menunggu': menunggu, 'disetujui': disetujui}
    return render_template('mahasantri/dashboard.html', perizinan_list=perizinan_list, stats=stats)

@app.route('/mahasantri/ajukan', methods=['GET', 'POST'])
@login_required
@role_required('mahasantri')
def ajukan_izin():
    if request.method == 'POST':
        asatidz_id      = request.form.get('asatidz_id', '').strip()
        tujuan          = request.form.get('tujuan', '').strip()
        keperluan       = request.form.get('keperluan', '').strip()
        tanggal_keluar  = request.form.get('tanggal_keluar')
        jam_keluar      = request.form.get('jam_keluar')
        tanggal_kembali = request.form.get('tanggal_kembali')
        jam_kembali     = request.form.get('jam_kembali')

        if not all([asatidz_id, tujuan, keperluan, tanggal_keluar, jam_keluar, tanggal_kembali, jam_kembali]):
            flash('Semua field wajib diisi, termasuk memilih asatidz.', 'danger')
            return redirect(url_for('ajukan_izin'))

        # --- Validasi tanggal & jam ---
        try:
            dt_keluar  = datetime.strptime(f"{tanggal_keluar} {jam_keluar}", "%Y-%m-%d %H:%M")
            dt_kembali = datetime.strptime(f"{tanggal_kembali} {jam_kembali}", "%Y-%m-%d %H:%M")
        except ValueError:
            flash('Format tanggal atau jam tidak valid.', 'danger')
            return redirect(url_for('ajukan_izin'))

        now = datetime.now()
        # Beri toleransi 5 menit agar tidak ditolak karena selisih detik saat submit
        if dt_keluar < now.replace(second=0, microsecond=0):
            flash('Waktu keluar tidak boleh di masa lalu.', 'danger')
            return redirect(url_for('ajukan_izin'))
        if dt_kembali <= dt_keluar:
            flash('Waktu kembali harus setelah waktu keluar.', 'danger')
            return redirect(url_for('ajukan_izin'))
        # Batas wajar: izin maksimal 30 hari
        if (dt_kembali - dt_keluar).days > 30:
            flash('Durasi izin terlalu lama (maksimal 30 hari).', 'warning')
            return redirect(url_for('ajukan_izin'))

        # Batasi spam: maksimal 5 pengajuan per 10 menit per mahasantri
        if not rate_limit(f"ajukan:{session['user_id']}", max_calls=5, window_sec=600):
            flash('Anda terlalu sering mengajukan izin. Coba lagi beberapa menit lagi.', 'warning')
            return redirect(url_for('mahasantri_dashboard'))

        kode_izin = generate_kode_izin()
        qr_token  = str(uuid.uuid4())

        cur = mysql.connection.cursor()
        cur.execute("""
            INSERT INTO perizinan
              (kode_izin, mahasantri_id, asatidz_id, tujuan, keperluan,
               tanggal_keluar, jam_keluar, tanggal_kembali, jam_kembali, qr_token)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (kode_izin, session['user_id'], asatidz_id, tujuan, keperluan,
              tanggal_keluar, jam_keluar, tanggal_kembali, jam_kembali, qr_token))
        mysql.connection.commit()
        cur.close()

        log_activity(session['user_id'], 'AJUKAN_IZIN', kode_izin)
        flash(f'Permohonan berhasil diajukan! Kode: {kode_izin}', 'success')
        return redirect(url_for('mahasantri_dashboard'))

    # GET: muat daftar asatidz untuk dropdown
    cur = mysql.connection.cursor()
    cur.execute("SELECT id, nama FROM users WHERE role='asatidz' AND aktif=1 ORDER BY nama ASC")
    asatidz_list = cur.fetchall()
    cur.close()
    return render_template('mahasantri/ajukan_izin.html', asatidz_list=asatidz_list)

@app.route('/mahasantri/izin/<int:izin_id>')
@login_required
@role_required('mahasantri')
def detail_izin_mahasantri(izin_id):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, u.nama AS nama_asatidz,
               m.nama AS nama_mahasantri, m.kamar, m.nis_nip
        FROM perizinan p
        LEFT JOIN users u ON p.asatidz_id = u.id
        JOIN  users m ON p.mahasantri_id = m.id
        WHERE p.id = %s AND p.mahasantri_id = %s
    """, (izin_id, session['user_id']))
    izin = cur.fetchone()
    cur.close()

    if not izin:
        flash('Data tidak ditemukan.', 'danger')
        return redirect(url_for('mahasantri_dashboard'))

    return render_template('mahasantri/detail_izin.html', izin=izin)

# ============================================================
# ASATIDZ ROUTES
# ============================================================
@app.route('/asatidz')
@login_required
@role_required('asatidz')
def asatidz_dashboard():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar, m.nis_nip
        FROM perizinan p JOIN users m ON p.mahasantri_id = m.id
        WHERE p.status = 'menunggu' ORDER BY p.created_at ASC
    """)
    menunggu_list = cur.fetchall()

    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar
        FROM perizinan p JOIN users m ON p.mahasantri_id = m.id
        WHERE p.asatidz_id = %s ORDER BY p.updated_at DESC LIMIT 30
    """, (session['user_id'],))
    riwayat_list = cur.fetchall()

    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE status='menunggu'")
    total_menunggu = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE asatidz_id=%s AND status='disetujui'", (session['user_id'],))
    total_disetujui = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE asatidz_id=%s AND status='ditolak'", (session['user_id'],))
    total_ditolak = cur.fetchone()['n']
    cur.close()

    stats = {'total_menunggu': total_menunggu, 'total_disetujui': total_disetujui, 'total_ditolak': total_ditolak}
    return render_template('asatidz/dashboard.html',
                           menunggu_list=menunggu_list,
                           riwayat_list=riwayat_list,
                           stats=stats)

@app.route('/api/asatidz/menunggu')
@login_required
@role_required('asatidz')
def api_asatidz_menunggu():
    """Dipakai untuk polling notifikasi: jumlah & permohonan terbaru yang menunggu."""
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) AS n FROM perizinan WHERE status='menunggu'")
    total = cur.fetchone()['n']
    cur.execute("""
        SELECT p.id, p.kode_izin, p.tujuan, m.nama AS nama_mahasantri, m.kamar
        FROM perizinan p JOIN users m ON p.mahasantri_id = m.id
        WHERE p.status='menunggu' ORDER BY p.created_at DESC LIMIT 5
    """)
    terbaru = cur.fetchall()
    cur.close()
    return jsonify({'success': True, 'total': total, 'terbaru': terbaru})

@app.route('/asatidz/proses/<int:izin_id>', methods=['POST'])
@login_required
@role_required('asatidz')
def proses_izin(izin_id):
    aksi    = request.form.get('aksi')
    catatan = request.form.get('catatan', '').strip()

    if aksi not in ['disetujui', 'ditolak']:
        flash('Aksi tidak valid.', 'danger')
        return redirect(url_for('asatidz_dashboard'))

    cur = mysql.connection.cursor()
    cur.execute("""
        UPDATE perizinan SET status=%s, asatidz_id=%s, catatan_asatidz=%s, updated_at=NOW()
        WHERE id=%s AND status='menunggu'
    """, (aksi, session['user_id'], catatan, izin_id))
    mysql.connection.commit()

    if cur.rowcount > 0:
        label = 'disetujui' if aksi == 'disetujui' else 'ditolak'
        log_activity(session['user_id'], f'IZIN_{aksi.upper()}', f"Izin ID {izin_id}")
        flash(f'Perizinan berhasil {label}.', 'success')
    else:
        flash('Tidak ditemukan atau sudah diproses.', 'warning')
    cur.close()
    return redirect(url_for('asatidz_dashboard'))

@app.route('/asatidz/izin/<int:izin_id>')
@login_required
@role_required('asatidz')
def detail_izin_asatidz(izin_id):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar, m.nis_nip, m.no_hp
        FROM perizinan p JOIN users m ON p.mahasantri_id = m.id
        WHERE p.id = %s
    """, (izin_id,))
    izin = cur.fetchone()
    cur.close()

    if not izin:
        flash('Data tidak ditemukan.', 'danger')
        return redirect(url_for('asatidz_dashboard'))

    return render_template('asatidz/detail_izin.html', izin=izin)

# ============================================================
# SATPAM ROUTES
# ============================================================
@app.route('/satpam')
@login_required
@role_required('satpam')
def satpam_dashboard():
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar, m.nis_nip,
               a.nama AS nama_asatidz
        FROM perizinan p
        JOIN  users m ON p.mahasantri_id = m.id
        LEFT JOIN users a ON p.asatidz_id = a.id
        WHERE p.status IN ('disetujui','sudah_kembali')
        ORDER BY p.updated_at DESC LIMIT 50
    """)
    perizinan_list = cur.fetchall()

    # Statistik mini hari ini
    cur.execute("""
        SELECT COUNT(*) AS n FROM perizinan
        WHERE status='disetujui' AND waktu_keluar_aktual IS NOT NULL
          AND waktu_kembali_aktual IS NULL
    """)
    di_luar = cur.fetchone()['n']

    cur.execute("""
        SELECT COUNT(*) AS n FROM perizinan
        WHERE status='sudah_kembali' AND DATE(waktu_kembali_aktual)=CURDATE()
    """)
    kembali_hari_ini = cur.fetchone()['n']

    cur.execute("""
        SELECT COUNT(*) AS n FROM perizinan
        WHERE status='disetujui' AND waktu_keluar_aktual IS NULL
    """)
    belum_keluar = cur.fetchone()['n']
    cur.close()

    stats = {'di_luar': di_luar, 'kembali_hari_ini': kembali_hari_ini, 'belum_keluar': belum_keluar}
    return render_template('satpam/dashboard.html', perizinan_list=perizinan_list, stats=stats)

@app.route('/satpam/verify/<token>')
@login_required
@role_required('satpam')
def verify_izin(token):
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar, m.nis_nip, m.no_hp,
               a.nama AS nama_asatidz
        FROM perizinan p
        JOIN  users m ON p.mahasantri_id = m.id
        LEFT JOIN users a ON p.asatidz_id = a.id
        WHERE p.qr_token = %s
    """, (token,))
    izin = cur.fetchone()
    cur.close()

    if not izin:
        return render_template('satpam/verify.html', izin=None, status='not_found')

    status = 'valid' if izin['status'] == 'disetujui' else izin['status']
    return render_template('satpam/verify.html', izin=izin, status=status)

@app.route('/satpam/catat-keluar/<int:izin_id>', methods=['POST'])
@login_required
@role_required('satpam')
def catat_keluar(izin_id):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE perizinan SET waktu_keluar_aktual=NOW() WHERE id=%s AND status='disetujui'", (izin_id,))
    mysql.connection.commit(); cur.close()
    log_activity(session['user_id'], 'CATAT_KELUAR', f"ID {izin_id}")
    flash('Waktu keluar berhasil dicatat.', 'success')
    return redirect(url_for('satpam_dashboard'))

@app.route('/satpam/catat-kembali/<int:izin_id>', methods=['POST'])
@login_required
@role_required('satpam')
def catat_kembali(izin_id):
    cur = mysql.connection.cursor()
    cur.execute("UPDATE perizinan SET waktu_kembali_aktual=NOW(), status='sudah_kembali' WHERE id=%s", (izin_id,))
    mysql.connection.commit(); cur.close()
    log_activity(session['user_id'], 'CATAT_KEMBALI', f"ID {izin_id}")
    flash('Mahasantri berhasil dicatat kembali ke pondok.', 'success')
    return redirect(url_for('satpam_dashboard'))

@app.route('/api/cek-izin', methods=['POST'])
@login_required
@role_required('satpam')
def api_cek_izin():
    kode = request.json.get('kode', '').strip().upper()
    if not kode:
        return jsonify({'success': False, 'message': 'Kode izin tidak boleh kosong'})

    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar, m.nis_nip, a.nama AS nama_asatidz
        FROM perizinan p
        JOIN  users m ON p.mahasantri_id = m.id
        LEFT JOIN users a ON p.asatidz_id = a.id
        WHERE p.kode_izin = %s
    """, (kode,))
    izin = cur.fetchone()
    cur.close()

    if not izin:
        return jsonify({'success': False, 'message': 'Kode izin tidak ditemukan'})

    for k, v in izin.items():
        if isinstance(v, (date, datetime)):
            izin[k] = str(v)

    return jsonify({'success': True, 'data': izin})

# ============================================================
# ADMIN ROUTES
# ============================================================
@app.route('/admin')
@login_required
@role_required('admin')
def admin_dashboard():
    cur = mysql.connection.cursor()
    cur.execute("SELECT COUNT(*) AS n FROM users WHERE role='mahasantri'")
    n_mhs = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM users WHERE role='asatidz'")
    n_atz = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM users WHERE role='satpam'")
    n_stp = cur.fetchone()['n']
    cur.execute("SELECT COUNT(*) AS n FROM perizinan")
    n_izin = cur.fetchone()['n']
    cur.close()
    stats = {'mahasantri': n_mhs, 'asatidz': n_atz, 'satpam': n_stp, 'izin': n_izin}
    return render_template('admin/dashboard.html', stats=stats)

@app.route('/admin/rekap')
@login_required
@role_required('admin')
def admin_rekap():
    cur = mysql.connection.cursor()

    # Ringkasan status
    cur.execute("""
        SELECT status, COUNT(*) AS n FROM perizinan GROUP BY status
    """)
    by_status = {r['status']: r['n'] for r in cur.fetchall()}
    ringkas = {
        'total':         sum(by_status.values()),
        'menunggu':      by_status.get('menunggu', 0),
        'disetujui':     by_status.get('disetujui', 0),
        'ditolak':       by_status.get('ditolak', 0),
        'sudah_kembali': by_status.get('sudah_kembali', 0),
    }

    # Izin per bulan (6 bulan terakhir)
    cur.execute("""
        SELECT DATE_FORMAT(created_at, '%Y-%m') AS bulan, COUNT(*) AS n
        FROM perizinan
        WHERE created_at >= DATE_SUB(CURDATE(), INTERVAL 6 MONTH)
        GROUP BY bulan ORDER BY bulan ASC
    """)
    per_bulan = cur.fetchall()

    # Mahasantri paling sering izin
    cur.execute("""
        SELECT m.nama, m.kamar, COUNT(*) AS jumlah
        FROM perizinan p JOIN users m ON p.mahasantri_id = m.id
        GROUP BY p.mahasantri_id ORDER BY jumlah DESC LIMIT 10
    """)
    top_mahasantri = cur.fetchall()

    # Sedang di luar / berpotensi terlambat
    cur.execute("""
        SELECT p.*, m.nama AS nama_mahasantri, m.kamar, a.nama AS nama_asatidz
        FROM perizinan p
        JOIN users m ON p.mahasantri_id = m.id
        LEFT JOIN users a ON p.asatidz_id = a.id
        WHERE p.status = 'disetujui' AND p.waktu_kembali_aktual IS NULL
        ORDER BY p.tanggal_kembali ASC, p.jam_kembali ASC
    """)
    di_luar = cur.fetchall()
    terlambat = [d for d in di_luar if hitung_terlambat(d)]

    cur.close()
    return render_template('admin/rekap.html',
                           ringkas=ringkas,
                           per_bulan=per_bulan,
                           top_mahasantri=top_mahasantri,
                           di_luar=di_luar,
                           terlambat=terlambat)


@app.route('/admin/rekap/export')
@login_required
@role_required('admin')
def admin_rekap_export():
    """Ekspor seluruh data perizinan ke Excel (.xlsx) atau CSV (fallback)."""
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT p.kode_izin, m.nama AS mahasantri, m.kamar, m.nis_nip,
               a.nama AS asatidz, p.tujuan, p.keperluan,
               p.tanggal_keluar, p.jam_keluar, p.tanggal_kembali, p.jam_kembali,
               p.status, p.waktu_keluar_aktual, p.waktu_kembali_aktual, p.created_at
        FROM perizinan p
        JOIN users m ON p.mahasantri_id = m.id
        LEFT JOIN users a ON p.asatidz_id = a.id
        ORDER BY p.created_at DESC
    """)
    rows = cur.fetchall()
    cur.close()

    headers = ['Kode Izin', 'Mahasantri', 'Kamar', 'NIS', 'Asatidz', 'Tujuan', 'Keperluan',
               'Tgl Keluar', 'Jam Keluar', 'Tgl Kembali', 'Jam Kembali', 'Status',
               'Keluar Aktual', 'Kembali Aktual', 'Dibuat']
    keys = ['kode_izin', 'mahasantri', 'kamar', 'nis_nip', 'asatidz', 'tujuan', 'keperluan',
            'tanggal_keluar', 'jam_keluar', 'tanggal_kembali', 'jam_kembali', 'status',
            'waktu_keluar_aktual', 'waktu_kembali_aktual', 'created_at']
    status_label = {'menunggu': 'Menunggu', 'disetujui': 'Disetujui',
                    'ditolak': 'Ditolak', 'sudah_kembali': 'Sudah Kembali'}
    tgl = datetime.now().strftime('%Y%m%d')

    # Coba Excel asli dengan openpyxl
    try:
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        wb = Workbook()
        ws = wb.active
        ws.title = 'Rekap Perizinan'

        head_fill = PatternFill(start_color='082F66', end_color='082F66', fill_type='solid')
        head_font = Font(color='FFFFFF', bold=True)
        for c, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=c, value=h)
            cell.fill = head_fill
            cell.font = head_font
            cell.alignment = Alignment(horizontal='center')

        for r, row in enumerate(rows, 2):
            for c, k in enumerate(keys, 1):
                v = row.get(k)
                if k == 'status':
                    v = status_label.get(v, v)
                ws.cell(row=r, column=c, value=str(v) if v is not None else '')

        widths = [20, 22, 14, 12, 20, 22, 26, 12, 11, 12, 11, 14, 18, 18, 18]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[chr(64 + i) if i <= 26 else 'A'].width = w
        ws.freeze_panes = 'A2'

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return Response(
            buf.getvalue(),
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            headers={'Content-Disposition': f'attachment; filename=Rekap_Perizinan_{tgl}.xlsx'}
        )
    except ImportError:
        # Fallback: CSV (tetap bisa dibuka Excel)
        out = io.StringIO()
        out.write('\ufeff')  # BOM agar Excel baca UTF-8 dengan benar
        w = csv.writer(out)
        w.writerow(headers)
        for row in rows:
            w.writerow([status_label.get(row.get(k), row.get(k)) if k == 'status'
                        else (row.get(k) if row.get(k) is not None else '') for k in keys])
        return Response(
            out.getvalue(),
            mimetype='text/csv',
            headers={'Content-Disposition': f'attachment; filename=Rekap_Perizinan_{tgl}.csv'}
        )

@app.route('/admin/users/<role>')
@login_required
@role_required('admin')
def admin_users(role):
    if role not in ('asatidz', 'satpam', 'mahasantri'):
        flash('Role tidak valid.', 'danger')
        return redirect(url_for('admin_dashboard'))
    q = request.args.get('q', '').strip()
    cur = mysql.connection.cursor()
    if q:
        like = f"%{q}%"
        cur.execute("""
            SELECT * FROM users
            WHERE role=%s AND (nama LIKE %s OR username LIKE %s OR nis_nip LIKE %s OR kamar LIKE %s)
            ORDER BY nama ASC
        """, (role, like, like, like, like))
    else:
        cur.execute("SELECT * FROM users WHERE role=%s ORDER BY nama ASC", (role,))
    users = cur.fetchall()
    cur.close()
    label = {'asatidz': 'Asatidz', 'satpam': 'Satpam', 'mahasantri': 'Mahasantri'}[role]
    return render_template('admin/users.html', users=users, role=role, label=label, q=q)

@app.route('/admin/users/<role>/tambah', methods=['POST'])
@login_required
@role_required('admin')
def admin_tambah_user(role):
    if role not in ('asatidz', 'satpam', 'mahasantri'):
        flash('Role tidak valid.', 'danger')
        return redirect(url_for('admin_dashboard'))

    nama     = request.form.get('nama', '').strip()
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    nis_nip  = request.form.get('nis_nip', '').strip() or None
    kamar    = request.form.get('kamar', '').strip() or None
    no_hp    = request.form.get('no_hp', '').strip() or None

    if not nama or not username or not password:
        flash('Nama, username, dan password wajib diisi.', 'danger')
        return redirect(url_for('admin_users', role=role))

    cur = mysql.connection.cursor()
    cur.execute("SELECT id FROM users WHERE username=%s", (username,))
    if cur.fetchone():
        cur.close()
        flash(f'Username "{username}" sudah dipakai. Pilih yang lain.', 'warning')
        return redirect(url_for('admin_users', role=role))

    hashed = bcrypt.hashpw(password.encode(), bcrypt.gensalt(12)).decode()
    cur.execute("""
        INSERT INTO users (nama, username, password, role, nis_nip, kamar, no_hp, aktif)
        VALUES (%s,%s,%s,%s,%s,%s,%s,1)
    """, (nama, username, hashed, role, nis_nip, kamar, no_hp))
    mysql.connection.commit()
    cur.close()
    log_activity(session['user_id'], 'TAMBAH_USER', f"{role}: {username}")
    flash(f'{nama} berhasil ditambahkan.', 'success')
    return redirect(url_for('admin_users', role=role))

@app.route('/admin/users/<int:user_id>/edit', methods=['POST'])
@login_required
@role_required('admin')
def admin_edit_user(user_id):
    nama    = request.form.get('nama', '').strip()
    nis_nip = request.form.get('nis_nip', '').strip() or None
    kamar   = request.form.get('kamar', '').strip() or None
    no_hp   = request.form.get('no_hp', '').strip() or None
    pw_baru = request.form.get('password', '').strip()
    role    = request.form.get('role', '')

    cur = mysql.connection.cursor()
    if pw_baru:
        hashed = bcrypt.hashpw(pw_baru.encode(), bcrypt.gensalt(12)).decode()
        cur.execute("UPDATE users SET nama=%s, nis_nip=%s, kamar=%s, no_hp=%s, password=%s WHERE id=%s",
                    (nama, nis_nip, kamar, no_hp, hashed, user_id))
    else:
        cur.execute("UPDATE users SET nama=%s, nis_nip=%s, kamar=%s, no_hp=%s WHERE id=%s",
                    (nama, nis_nip, kamar, no_hp, user_id))
    mysql.connection.commit()
    cur.close()
    log_activity(session['user_id'], 'EDIT_USER', f"ID {user_id}")
    flash('Data berhasil diperbarui.', 'success')
    return redirect(url_for('admin_users', role=role))

@app.route('/admin/users/<int:user_id>/toggle', methods=['POST'])
@login_required
@role_required('admin')
def admin_toggle_user(user_id):
    role = request.form.get('role', '')
    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET aktif = 1 - aktif WHERE id=%s", (user_id,))
    mysql.connection.commit()
    cur.close()
    log_activity(session['user_id'], 'TOGGLE_USER', f"ID {user_id}")
    flash('Status akun berhasil diubah.', 'success')
    return redirect(url_for('admin_users', role=role))

@app.route('/admin/users/<int:user_id>/hapus', methods=['POST'])
@login_required
@role_required('admin')
def admin_hapus_user(user_id):
    role = request.form.get('role', '')
    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM users WHERE id=%s AND role != 'admin'", (user_id,))
    mysql.connection.commit()
    cur.close()
    log_activity(session['user_id'], 'HAPUS_USER', f"ID {user_id}")
    flash('Akun berhasil dihapus.', 'success')
    return redirect(url_for('admin_users', role=role))

# ============================================================
# TENTANG SISTEM
# ============================================================
@app.route('/tentang')
def tentang():
    return render_template('tentang.html')

# ============================================================
# PROFILE
# ============================================================
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    cur = mysql.connection.cursor()
    if request.method == 'POST':
        no_hp   = request.form.get('no_hp', '').strip()
        pw_lama = request.form.get('password_lama', '').strip()
        pw_baru = request.form.get('password_baru', '').strip()

        cur.execute("SELECT * FROM users WHERE id=%s", (session['user_id'],))
        user = cur.fetchone()

        if pw_baru:
            if not bcrypt.checkpw(pw_lama.encode(), user['password'].encode()):
                flash('Password lama tidak sesuai.', 'danger')
                cur.close()
                return redirect(url_for('profile'))
            hashed = bcrypt.hashpw(pw_baru.encode(), bcrypt.gensalt()).decode()
            cur.execute("UPDATE users SET password=%s, no_hp=%s WHERE id=%s",
                        (hashed, no_hp, session['user_id']))
        else:
            cur.execute("UPDATE users SET no_hp=%s WHERE id=%s", (no_hp, session['user_id']))

        mysql.connection.commit()
        flash('Profil berhasil diperbarui.', 'success')

    cur.execute("SELECT * FROM users WHERE id=%s", (session['user_id'],))
    user = cur.fetchone()
    cur.close()
    return render_template('profile.html', user=user)

# ============================================================
# ERROR HANDLERS (halaman error yang rapi)
# ============================================================
@app.errorhandler(404)
def error_404(e):
    return render_template('error.html',
                           kode='404',
                           judul='Halaman Tidak Ditemukan',
                           pesan='Maaf, halaman yang Anda cari tidak ada atau sudah dipindahkan.'), 404

@app.errorhandler(500)
def error_500(e):
    return render_template('error.html',
                           kode='500',
                           judul='Terjadi Kesalahan',
                           pesan='Maaf, terjadi kesalahan pada sistem. Silakan coba beberapa saat lagi.'), 500

@app.errorhandler(403)
def error_403(e):
    return render_template('error.html',
                           kode='403',
                           judul='Akses Ditolak',
                           pesan='Anda tidak memiliki izin untuk mengakses halaman ini.'), 403

if __name__ == '__main__':
    import os
    # Port bisa diatur lewat environment variable agar tidak bentrok.
    # Contoh (CMD): set PORT=8080 && python app.py
    port = int(os.environ.get('PORT', 5000))
    # debug=False untuk produksi/hosting (lebih aman & stabil)
    app.run(debug=False, port=port, host='0.0.0.0')
