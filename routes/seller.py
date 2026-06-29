import os
from flask import Blueprint, render_template, redirect, url_for, request, flash
from flask_login import login_required, current_user
from functools import wraps
from werkzeug.utils import secure_filename
from models.produk import Produk
from models.kategori import Kategori
from config import UPLOAD_FOLDER
from services.gsheet_sync import sync_seller

seller_bp = Blueprint('seller', __name__, url_prefix='/seller')

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def seller_required(f):
    """Decorator untuk memastikan user adalah seller."""
    @wraps(f)
    @login_required
    def decorated_function(*args, **kwargs):
        if current_user.role != 'seller':
            flash('Akses ditolak. Anda bukan seller.', 'danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


@seller_bp.route('/')
@seller_required
def dashboard():
    """Dashboard seller dengan analytics profesional."""
    from models.database import get_db
    from models.rating import Rating
    from models.user import User
    from models.wishlist import Wishlist
    import datetime

    db = get_db()
    seller_id = current_user.id

    # === BASIC STATS ===
    produk_list = Produk.get_by_seller(seller_id)
    total_produk = len(produk_list)

    # Rating stats
    rating_stats = db.execute('''
        SELECT COUNT(r.id) as total_ratings,
               COALESCE(AVG(r.score), 0) as avg_rating,
               COUNT(CASE WHEN r.score >= 4 THEN 1 END) as positive_ratings
        FROM ratings r
        JOIN produk p ON r.produk_id = p.id
        WHERE p.seller_id = ?
    ''', (seller_id,)).fetchone()

    # === REVENUE & SALES STATS ===
    # Asumsi ada tabel orders/transactions (untuk sekarang pakai estimasi)
    sales_stats = db.execute('''
        SELECT COUNT(DISTINCT r.user_id) as unique_customers,
               COUNT(r.id) as total_interactions,
               COALESCE(AVG(r.score), 0) as avg_rating
        FROM ratings r
        JOIN produk p ON r.produk_id = p.id
        WHERE p.seller_id = ?
    ''', (seller_id,)).fetchone()

    # === PRODUCT PERFORMANCE ===
    top_products = db.execute('''
        SELECT p.id, p.nama, p.harga, p.stok, p.gambar,
               COUNT(r.id) as total_ratings,
               COALESCE(AVG(r.score), 0) as avg_rating
        FROM produk p
        LEFT JOIN ratings r ON p.id = r.produk_id
        WHERE p.seller_id = ?
        GROUP BY p.id
        ORDER BY COUNT(r.id) DESC, avg_rating DESC
        LIMIT 5
    ''', (seller_id,)).fetchall()

    # === RECENT ACTIVITIES ===
    recent_ratings = db.execute('''
        SELECT r.score, r.review, r.created_at,
               p.nama as produk_nama,
               u.nama_lengkap as customer_nama
        FROM ratings r
        JOIN produk p ON r.produk_id = p.id
        JOIN users u ON r.user_id = u.id
        WHERE p.seller_id = ?
        ORDER BY r.created_at DESC
        LIMIT 5
    ''', (seller_id,)).fetchall()

    # === MONTHLY TRENDS (last 6 months) ===
    monthly_data = []
    for i in range(5, -1, -1):
        date = datetime.datetime.now() - datetime.timedelta(days=30*i)
        month_start = date.replace(day=1)
        month_end = (month_start + datetime.timedelta(days=32)).replace(day=1) - datetime.timedelta(days=1)

        month_stats = db.execute('''
            SELECT COUNT(r.id) as ratings_count,
                   COALESCE(AVG(r.score), 0) as avg_rating
            FROM ratings r
            JOIN produk p ON r.produk_id = p.id
            WHERE p.seller_id = ? AND r.created_at BETWEEN ? AND ?
        ''', (seller_id, month_start.strftime('%Y-%m-%d'), month_end.strftime('%Y-%m-%d'))).fetchone()

        monthly_data.append({
            'month': month_start.strftime('%b %Y'),
            'ratings': month_stats['ratings_count'],
            'avg_rating': round(month_stats['avg_rating'], 1)
        })

    # === STOCK ALERTS ===
    low_stock_products = [p for p in produk_list if p.stok <= 5 and p.stok > 0]
    out_of_stock_products = [p for p in produk_list if p.stok == 0]

    # === COMPILE STATS ===
    stats = {
        'total_produk': total_produk,
        'total_ratings': rating_stats['total_ratings'],
        'avg_rating': round(rating_stats['avg_rating'], 1) if rating_stats['avg_rating'] else 0,
        'positive_ratings': rating_stats['positive_ratings'],
        'unique_customers': sales_stats['unique_customers'],
        'total_interactions': sales_stats['total_interactions'],
        'low_stock_count': len(low_stock_products),
        'out_of_stock_count': len(out_of_stock_products)
    }

    kategori_list = Kategori.get_all()

    return render_template('seller/dashboard.html',
                           produk_list=produk_list,
                           stats=stats,
                           top_products=top_products,
                           recent_ratings=recent_ratings,
                           monthly_data=monthly_data,
                           low_stock_products=low_stock_products,
                           out_of_stock_products=out_of_stock_products,
                           kategori_list=kategori_list)


@seller_bp.route('/produk/tambah', methods=['GET', 'POST'])
@seller_required
def tambah_produk():
    """Form tambah produk baru."""
    if request.method == 'POST':
        nama = request.form.get('nama', '').strip()
        deskripsi = request.form.get('deskripsi', '').strip()
        harga = request.form.get('harga', type=float, default=0)
        stok = request.form.get('stok', type=int, default=0)
        kategori_id = request.form.get('kategori_id', type=int)
        tersedia = 1 if request.form.get('tersedia') == 'on' else 0

        # Handle upload gambar
        gambar = 'default.jpg'
        if 'gambar' in request.files:
            file = request.files['gambar']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                # Tambahkan timestamp untuk menghindari duplikat
                import time
                filename = f"{int(time.time())}_{filename}"
                os.makedirs(UPLOAD_FOLDER, exist_ok=True)
                file.save(os.path.join(UPLOAD_FOLDER, filename))
                gambar = filename

        if not nama:
            flash('Nama produk wajib diisi', 'danger')
        elif harga <= 0:
            flash('Harga harus lebih dari 0', 'danger')
        else:
            produk_id = Produk.create(nama, deskripsi, harga, stok, gambar, kategori_id, current_user.id, tersedia, None)
            if produk_id:
                flash(f'Produk "{nama}" berhasil ditambahkan!', 'success')
                # Auto-sync ke Google Sheets (background)
                sync_seller(current_user.id)
                return redirect(url_for('seller.dashboard'))
            else:
                flash('Gagal menambahkan produk', 'danger')

    kategori_list = Kategori.get_all()
    return render_template('seller/produk_form.html', kategori_list=kategori_list, produk=None)



@seller_bp.route('/produk/edit/<int:produk_id>', methods=['GET', 'POST'])
@seller_required
def edit_produk(produk_id):
    """Form edit produk."""
    produk = Produk.get_by_id(produk_id)
    if not produk or produk.seller_id != current_user.id:
        flash('Produk tidak ditemukan atau bukan milik Anda', 'danger')
        return redirect(url_for('seller.dashboard'))

    if request.method == 'POST':
        nama = request.form.get('nama', '').strip()
        deskripsi = request.form.get('deskripsi', '').strip()
        harga = request.form.get('harga', type=float, default=0)
        stok = request.form.get('stok', type=int, default=0)
        kategori_id = request.form.get('kategori_id', type=int)
        tersedia = 1 if request.form.get('tersedia') == 'on' else 0

        gambar = produk.gambar
        if 'gambar' in request.files:
            file = request.files['gambar']
            if file and file.filename and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                import time
                filename = f"{int(time.time())}_{filename}"
                os.makedirs(UPLOAD_FOLDER, exist_ok=True)
                file.save(os.path.join(UPLOAD_FOLDER, filename))
                gambar = filename

        if not nama:
            flash('Nama produk wajib diisi', 'danger')
        elif harga <= 0:
            flash('Harga harus lebih dari 0', 'danger')
        else:
            Produk.update(produk_id, nama, deskripsi, harga, stok, gambar, kategori_id, tersedia, None)
            flash(f'Produk "{nama}" berhasil diupdate!', 'success')
            # Auto-sync ke Google Sheets (background)
            sync_seller(current_user.id)
            return redirect(url_for('seller.dashboard'))

    kategori_list = Kategori.get_all()
    return render_template('seller/produk_form.html', kategori_list=kategori_list, produk=produk)



@seller_bp.route('/produk/hapus/<int:produk_id>', methods=['POST'])
@seller_required
def hapus_produk(produk_id):
    """Hapus produk."""
    produk = Produk.get_by_id(produk_id)
    if not produk or produk.seller_id != current_user.id:
        flash('Produk tidak ditemukan atau bukan milik Anda', 'danger')
    else:
        Produk.delete(produk_id)
        flash(f'Produk "{produk.nama}" berhasil dihapus', 'success')
        # Auto-sync ke Google Sheets (background)
        sync_seller(current_user.id)
    return redirect(url_for('seller.dashboard'))


@seller_bp.route('/operasional', methods=['GET', 'POST'])
@seller_required
def kelola_operasional():
    """Kelola jadwal operasional milik seller sendiri."""
    from models.database import get_db
    db = get_db()

    if request.method == 'POST':
        try:
            for day_idx in range(7):
                is_open = 1 if request.form.get(f'is_open_{day_idx}') == '1' else 0
                buka_jam = request.form.get(f'buka_jam_{day_idx}', '08:00').strip() or '08:00'
                tutup_jam = request.form.get(f'tutup_jam_{day_idx}', '17:00').strip() or '17:00'
                db.execute(
                    '''
                    UPDATE seller_operasional
                    SET buka_jam = ?, tutup_jam = ?, is_open = ?
                    WHERE seller_id = ? AND hari_index = ?
                    ''',
                    (buka_jam, tutup_jam, is_open, current_user.id, day_idx)
                )
            db.commit()
            flash('Jadwal operasional toko Anda berhasil diperbarui.', 'success')
        except Exception as e:
            db.rollback()
            flash(f'Gagal menyimpan jadwal: {e}', 'danger')
        return redirect(url_for('seller.kelola_operasional'))

    rows = db.execute(
        '''
        SELECT hari_index, hari_nama, buka_jam, tutup_jam, is_open
        FROM seller_operasional
        WHERE seller_id = ?
        ORDER BY hari_index ASC
        ''',
        (current_user.id,)
    ).fetchall()
    
    # Jika belum ada jadwal (misal seller baru register tapi seed-nya belum jalan)
    if not rows:
        schedule_seed = [
            (0, 'Senin', '08:00', '17:00', 1),
            (1, 'Selasa', '08:00', '17:00', 1),
            (2, 'Rabu', '08:00', '17:00', 1),
            (3, 'Kamis', '08:00', '17:00', 1),
            (4, 'Jumat', '08:00', '17:00', 1),
            (5, 'Sabtu', '08:00', '17:00', 1),
            (6, 'Minggu', '08:00', '17:00', 0),
        ]
        seller_schedule = [(current_user.id, s[0], s[1], s[2], s[3], s[4]) for s in schedule_seed]
        db.executemany(
            '''
            INSERT OR IGNORE INTO seller_operasional
            (seller_id, hari_index, hari_nama, buka_jam, tutup_jam, is_open)
            VALUES (?, ?, ?, ?, ?, ?)
            ''',
            seller_schedule
        )
        db.commit()
        rows = db.execute(
            '''
            SELECT hari_index, hari_nama, buka_jam, tutup_jam, is_open
            FROM seller_operasional
            WHERE seller_id = ?
            ORDER BY hari_index ASC
            ''',
            (current_user.id,)
        ).fetchall()

    schedule = [dict(row) for row in rows]
    kategori_list = Kategori.get_all()
    return render_template(
        'seller/operasional.html',
        schedule=schedule,
        kategori_list=kategori_list
    )


@seller_bp.route('/profil', methods=['GET', 'POST'])
@seller_required
def edit_profil():
    """Edit informasi profil toko / seller."""
    from models.database import get_db
    db = get_db()
    
    if request.method == 'POST':
        nama_lengkap = request.form.get('nama_lengkap', '').strip()
        alamat = request.form.get('alamat', '').strip()
        no_telepon = request.form.get('no_telepon', '').strip()
        kecamatan = request.form.get('kecamatan', '').strip() or 'Kendari'
        
        if not nama_lengkap:
            flash('Nama Toko wajib diisi', 'danger')
        else:
            try:
                db.execute('''
                    UPDATE users 
                    SET nama_lengkap = ?, alamat = ?, no_telepon = ?, kecamatan = ?
                    WHERE id = ?
                ''', (nama_lengkap, alamat, no_telepon, kecamatan, current_user.id))
                db.commit()
                flash('Informasi toko berhasil diperbarui!', 'success')
                return redirect(url_for('seller.edit_profil'))
            except Exception as e:
                db.rollback()
                flash(f'Gagal memperbarui informasi toko: {e}', 'danger')
                
    kategori_list = Kategori.get_all()
    return render_template('seller/profil.html', kategori_list=kategori_list)


@seller_bp.route('/export_excel')
@seller_required
def export_excel():
    """Ekspor data toko, produk, dan jam operasional seller ke file Excel (.xlsx)."""
    import io
    import pandas as pd
    from flask import send_file
    from models.database import get_db

    db = get_db()
    seller_id = current_user.id

    # 1. Sheet Profil Toko
    profil_data = {
        "Kategori Data": [
            "Nama Toko / UMKM",
            "Username",
            "Email",
            "No. Telepon",
            "Kecamatan",
            "Alamat Lengkap",
            "Tanggal Bergabung"
        ],
        "Detail Informasi": [
            current_user.nama_lengkap,
            current_user.username,
            current_user.email,
            current_user.no_telepon or '-',
            current_user.kecamatan or 'Kendari',
            current_user.alamat or '-',
            current_user.created_at
        ]
    }
    df_profil = pd.DataFrame(profil_data)

    # 2. Sheet Daftar Produk
    produk_rows = db.execute('''
        SELECT p.nama, k.nama as kategori_nama, p.harga, p.stok, p.tersedia, p.deskripsi
        FROM produk p
        LEFT JOIN kategori k ON p.kategori_id = k.id
        WHERE p.seller_id = ?
    ''', (seller_id,)).fetchall()

    prod_list = []
    for idx, r in enumerate(produk_rows, start=1):
        prod_list.append({
            "No": idx,
            "Nama Produk": r['nama'],
            "Kategori": r['kategori_nama'] or '-',
            "Harga (Rp)": r['harga'],
            "Stok": r['stok'],
            "Status Ketersediaan": "Tersedia" if r['tersedia'] == 1 else "Habis / Tidak Tersedia",
            "Deskripsi Produk": r['deskripsi'] or '-'
        })
    df_produk = pd.DataFrame(prod_list) if prod_list else pd.DataFrame(columns=[
        "No", "Nama Produk", "Kategori", "Harga (Rp)", "Stok", "Status Ketersediaan", "Deskripsi Produk"
    ])

    # 3. Sheet Jam Operasional
    operasional_rows = db.execute('''
        SELECT hari_nama, buka_jam, tutup_jam, is_open
        FROM seller_operasional
        WHERE seller_id = ?
        ORDER BY hari_index ASC
    ''', (seller_id,)).fetchall()

    op_list = []
    for r in operasional_rows:
        op_list.append({
            "Hari": r['hari_nama'],
            "Jam Buka": r['buka_jam'],
            "Jam Tutup": r['tutup_jam'],
            "Status Operasional": "Buka" if r['is_open'] == 1 else "Tutup / Libur"
        })
    df_operasional = pd.DataFrame(op_list) if op_list else pd.DataFrame(columns=[
        "Hari", "Jam Buka", "Jam Tutup", "Status Operasional"
    ])

    # Buat file excel di memory
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df_profil.to_excel(writer, sheet_name='Profil Toko', index=False)
        df_produk.to_excel(writer, sheet_name='Daftar Produk', index=False)
        df_operasional.to_excel(writer, sheet_name='Jadwal Operasional', index=False)

        # Auto-adjust column widths agar rapi
        for sheet_name in writer.sheets:
            worksheet = writer.sheets[sheet_name]
            for col in worksheet.columns:
                max_len = 0
                col_letter = col[0].column_letter
                for cell in col:
                    val = cell.value or ''
                    max_len = max(max_len, len(str(val)))
                worksheet.column_dimensions[col_letter].width = max(max_len + 3, 12)

    output.seek(0)
    filename = f"Data_Toko_{current_user.username}.xlsx"
    return send_file(
        output,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name=filename
    )

