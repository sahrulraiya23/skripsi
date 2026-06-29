import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "umkm_kendari.db")

def main():
    conn = sqlite3.connect(DATABASE_PATH)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    
    print("--- CATEGORIES ---")
    cats = c.execute("SELECT id, nama FROM kategori").fetchall()
    for cat in cats:
        print(f"ID: {cat['id']}, Name: {cat['nama']}")
        
    print("\n--- SELLERS ---")
    sellers = c.execute("SELECT id, username, nama_lengkap, no_telepon, alamat FROM users WHERE role = 'seller'").fetchall()
    print(f"Total Sellers: {len(sellers)}")
    for s in sellers[:10]:
        print(f"ID: {s['id']}, Username: {s['username']}, Name: {s['nama_lengkap']}")
    if len(sellers) > 10:
        print("...")

    print("\n--- PRODUCTS COUNT ---")
    count = c.execute("SELECT count(*) as total FROM produk").fetchone()
    print(f"Total Products: {count['total']}")
    
    print("\n--- NEWEST 10 PRODUCTS ---")
    products = c.execute("SELECT p.id, p.nama, p.harga, p.kecamatan, u.nama_lengkap as seller FROM produk p JOIN users u ON p.seller_id = u.id ORDER BY p.id DESC LIMIT 10").fetchall()
    for p in products:
        print(f"ID: {p['id']}, Name: {p['nama']}, Price: {p['harga']}, District: {p['kecamatan']}, Seller: {p['seller']}")
        
    conn.close()

if __name__ == '__main__':
    main()
