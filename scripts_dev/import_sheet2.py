import csv
import sqlite3
import os
import re
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "umkm_kendari.db")
CSV_PATH = os.path.join(BASE_DIR, "Data umkmmmm - Sheet2.csv")

def get_safe_username(name):
    # Remove non-alphanumeric, replace spaces with underscores
    safe_name = re.sub(r'[^a-zA-Z0-9]', '', name.replace(' ', '_')).lower()
    return f"{safe_name}"

def clean_price(price_str):
    try:
        price_str = price_str.replace('Rp', '').replace('.', '').replace(',', '').strip()
        if '/' in price_str:
            price_str = price_str.split('/')[0].strip()
        val = float(price_str)
        if 0 < val < 100:
            val = val * 1000
        return val
    except:
        return 0.0

def map_category(kategori_str, cat_map):
    k = kategori_str.strip().lower()
    if not k:
        return None
    # direct match
    if k in cat_map:
        return cat_map[k]
    # partial/misspelling checks
    if 'kulin' in k or 'uliner' in k:
        return cat_map.get('kuliner')
    if 'fash' in k or 'fahis' in k or 'fahion' in k:
        return cat_map.get('fashion')
    if 'kriy' in k:
        return cat_map.get('kriya')
    if 'jas' in k:
        return cat_map.get('jasa')
    if 'rit' in k or 'ret' in k:
        return cat_map.get('retail')
    if 'dig' in k:
        return cat_map.get('digital')
    if 'kes' in k or 'herbal' in k:
        return cat_map.get('kesehatan')
    if 'agr' in k:
        return cat_map.get('agro')
    
    # Fallback to general substring search
    for name, cid in cat_map.items():
        if name in k or k in name:
            return cid
    return None

def main():
    if not os.path.exists(DATABASE_PATH):
        print(f"Error: Database {DATABASE_PATH} not found.")
        return
        
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Get categories mapping
    categories = c.execute("SELECT id, nama FROM kategori").fetchall()
    cat_map = {row['nama'].lower(): row['id'] for row in categories}

    inserted_umkm = 0
    inserted_produk = 0
    skipped_produk = 0

    print(f"Opening CSV from {CSV_PATH}...")
    with open(CSV_PATH, mode="r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=',')
        for row_idx, row in enumerate(reader, start=2):
            nama_umkm = row.get('nama umkm', '').strip()
            no_telpon = row.get('no telpon', '').strip()
            alamat = row.get('alamat', '').strip()
            produk = row.get('produk', '').strip()
            harga_raw = row.get('harga', '').strip()
            kategori = row.get('kategori', '').strip()
            kecamatan = row.get('kecamatan', '').strip()

            if not nama_umkm or not produk:
                print(f"Row {row_idx}: Skipped due to missing nama umkm or produk name.")
                continue

            username = get_safe_username(nama_umkm)
            email = f"{username}@umkm.id"

            # Check if UMKM (seller) exists
            seller = c.execute("SELECT id FROM users WHERE role = 'seller' AND (username = ? OR nama_lengkap = ?)", (username, nama_umkm)).fetchone()
            if not seller:
                c.execute(
                    "INSERT INTO users (username, email, password_hash, role, nama_lengkap, alamat, no_telepon) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (username, email, generate_password_hash('seller123'), 'seller', nama_umkm, alamat, no_telpon)
                )
                seller_id = c.lastrowid
                
                # Add operasional
                schedule = [
                    (0, 'Senin', '08:00', '17:00', 1),
                    (1, 'Selasa', '08:00', '17:00', 1),
                    (2, 'Rabu', '08:00', '17:00', 1),
                    (3, 'Kamis', '08:00', '17:00', 1),
                    (4, 'Jumat', '08:00', '17:00', 1),
                    (5, 'Sabtu', '08:00', '17:00', 1),
                    (6, 'Minggu', '08:00', '17:00', 0),
                ]
                seller_schedule = [(seller_id, s[0], s[1], s[2], s[3], s[4]) for s in schedule]
                c.executemany(
                    "INSERT OR IGNORE INTO seller_operasional (seller_id, hari_index, hari_nama, buka_jam, tutup_jam, is_open) VALUES (?, ?, ?, ?, ?, ?)",
                    seller_schedule
                )
                inserted_umkm += 1
            else:
                seller_id = seller['id']

            # Process Category mapping
            kategori_id = map_category(kategori, cat_map)
            if not kategori_id:
                # Default fallback to first category in map (usually Kuliner or Retail)
                kategori_id = list(cat_map.values())[0] if cat_map else None
                print(f"Row {row_idx}: Category '{kategori}' not found. Defaulting to category ID: {kategori_id}")

            # Check if product exists for this seller
            prod = c.execute("SELECT id FROM produk WHERE nama = ? AND seller_id = ?", (produk, seller_id)).fetchone()
            if not prod:
                harga = clean_price(harga_raw)
                # Omit/skip optional fields (deskripsi -> '', stok -> 0)
                c.execute(
                    "INSERT INTO produk (nama, deskripsi, harga, stok, gambar, kategori_id, seller_id, kecamatan, tersedia) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (produk, "", harga, 0, 'default.jpg', kategori_id, seller_id, kecamatan, 1)
                )
                inserted_produk += 1
            else:
                skipped_produk += 1

    conn.commit()
    conn.close()
    print("\n" + "="*50)
    print("IMPORT SUMMARY")
    print("="*50)
    print(f"New Sellers Inserted  : {inserted_umkm}")
    print(f"New Products Inserted : {inserted_produk}")
    print(f"Products Skipped (exists): {skipped_produk}")
    print("="*50)

if __name__ == '__main__':
    main()
