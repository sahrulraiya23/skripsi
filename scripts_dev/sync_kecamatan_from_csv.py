import csv
import sqlite3
import os
import re

def normalize_name(name):
    # Lowercase and remove all non-alphanumeric characters
    return re.sub(r'[^a-z0-9]', '', name.lower().strip())

def normalize_kecamatan(kec):
    k = kec.strip().lower()
    if not k:
        return 'Kendari'
    
    if k in ['kambu', 'kambu', 'kambu']:
        return 'Kambu'
    if k in ['lepo-lepo', 'lepo lepo', 'baruga', 'baruga']:
        return 'Baruga'
    if k in ['poasia']:
        return 'Poasia'
    if k in ['puuwatu']:
        return 'Puuwatu'
    if k in ['kadia']:
        return 'Kadia'
    if 'wua' in k:
        return 'Wua-Wua'
    if 'barat' in k:
        return 'Kendari Barat'
    if k in ['kendari']:
        return 'Kendari'
    if k in ['abeli']:
        return 'Abeli'
    if k in ['nambo']:
        return 'Nambo'
    if k in ['kriya']:
        # Fallback if category was mistaken
        return 'Kambu'
    
    # Capitalize first letter of each word
    return k.title()

def main():
    db_path = 'umkm_kendari.db'
    sheet1_path = 'Data umkmmmm - Sheet1 (1).csv'
    sheet2_path = 'Data umkmmmm - Sheet2.csv'

    # Build mapping from CSV files
    csv_mappings = {}

    for path in [sheet1_path, sheet2_path]:
        if not os.path.exists(path):
            print(f"Warning: File {path} not found.")
            continue
            
        print(f"Reading subdistricts from {path}...")
        with open(path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            for row in reader:
                umkm_name = row.get('nama umkm', '').strip()
                kecamatan = row.get('kecamatan', '').strip()
                if umkm_name and kecamatan:
                    norm_name = normalize_name(umkm_name)
                    norm_kec = normalize_kecamatan(kecamatan)
                    csv_mappings[norm_name] = norm_kec

    # Connect to database and update
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    sellers = c.execute("SELECT id, username, nama_lengkap, kecamatan FROM users WHERE role = 'seller'").fetchall()
    
    updated_count = 0
    not_found_in_csv = 0
    already_correct = 0

    print("\nSynchronizing database with CSV kecamatan values...")
    for seller in sellers:
        sid = seller['id']
        name = seller['nama_lengkap']
        current_kec = seller['kecamatan']
        
        norm_db_name = normalize_name(name)
        
        # Check if we have this seller in the CSV files
        if norm_db_name in csv_mappings:
            target_kec = csv_mappings[norm_db_name]
            if current_kec != target_kec:
                c.execute("UPDATE users SET kecamatan = ? WHERE id = ?", (target_kec, sid))
                print(f"Updated: '{name}' | DB: '{current_kec}' -> CSV: '{target_kec}'")
                updated_count += 1
            else:
                already_correct += 1
        else:
            not_found_in_csv += 1

    # Update all products kecamatan to match their seller's correct subdistrict
    c.execute("""
        UPDATE produk
        SET kecamatan = (SELECT u.kecamatan FROM users u WHERE u.id = produk.seller_id)
        WHERE EXISTS (SELECT 1 FROM users u WHERE u.id = produk.seller_id)
    """)

    conn.commit()
    conn.close()

    print("\nSync Summary:")
    print(f"- Corrected to match CSV : {updated_count}")
    print(f"- Already matching CSV   : {already_correct}")
    print(f"- Sellers not in CSV files: {not_found_in_csv}")

if __name__ == '__main__':
    main()
