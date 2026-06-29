import sqlite3

def parse_kecamatan(alamat):
    if not alamat:
        return None
    
    addr_lower = alamat.lower()
    
    # Specific street and neighborhood mapping for Kendari
    if any(k in addr_lower for k in ['kendari barat', 'kendari bar.', 'kemaraya', 'sanua', 'cumi-cumi', 'cumi cumi', 'sodoha', 'dapu-dapura']):
        return 'Kendari Barat'
    if any(k in addr_lower for k in ['wua-wua', 'wua wua', 'bonggoeya', 'anawai', 'mekar indah', 'tunggala']):
        return 'Wua-Wua'
    if any(k in addr_lower for k in ['kambu', 'hea mokodompit', 'mokodompit', 'rauf tarimana', 'tarimana', 'ah nasution', 'jend ah nasution', 'nasution', 'kampus baru', 'uho', 'orinunggu', 'mokoau', 'tawang alun']):
        return 'Kambu'
    if any(k in addr_lower for k in ['mandonga', 'korumba', 'saranani', 'silondae', 'abdullah silondae', 'sam ratulangi', 'ratulangi']):
        return 'Mandonga'
    if any(k in addr_lower for k in ['baruga', 'lepo-lepo', 'lepo lepo', 'wundudopi', 'katamso', 'brigjen katamso', 'baruga nusantara', 'lacinta']):
        return 'Baruga'
    if any(k in addr_lower for k in ['kadia', 'anaiwoi', 'bende', 'ahmad dahlan', 'sorumba', 'sewangi', 'mt haryono', 'haryono']):
        return 'Kadia'
    if any(k in addr_lower for k in ['puuwatu', 'tobuuha', 'watulondo', 'punggolaka', 'latsitarda']):
        return 'Puuwatu'
    if any(k in addr_lower for k in ['poasia', 'anggoeya', 'anduonohu', 'bunggasi', 'haluoleo', 'poros bandara']):
        return 'Poasia'
    if 'nambo' in addr_lower or 'petoaha' in addr_lower:
        return 'Nambo'
    if 'abeli' in addr_lower:
        return 'Abeli'
    if 'kec. kendari' in addr_lower and 'bar' not in addr_lower:
        return 'Kendari'
        
    return None

def main():
    conn = sqlite3.connect('umkm_kendari.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    sellers = c.execute("SELECT id, nama_lengkap, alamat, kecamatan FROM users WHERE role = 'seller'").fetchall()
    
    updated_count = 0
    skipped_count = 0
    no_address_count = 0

    print("Running enhanced subdistrict correction based on street/neighborhood details...")
    for seller in sellers:
        sid = seller['id']
        name = seller['nama_lengkap']
        alamat = seller['alamat']
        current_kec = seller['kecamatan']

        if not alamat:
            no_address_count += 1
            continue

        detected_kec = parse_kecamatan(alamat)
        if detected_kec and detected_kec != current_kec:
            c.execute("UPDATE users SET kecamatan = ? WHERE id = ?", (detected_kec, sid))
            print(f"Updated: '{name}' | Address: '{alamat}' | '{current_kec}' -> '{detected_kec}'")
            updated_count += 1
        else:
            skipped_count += 1

    # Update all products to match their seller's correct subdistrict
    c.execute("""
        UPDATE produk
        SET kecamatan = (SELECT u.kecamatan FROM users u WHERE u.id = produk.seller_id)
        WHERE EXISTS (SELECT 1 FROM users u WHERE u.id = produk.seller_id)
    """)
    
    conn.commit()
    conn.close()

    print("\nCorrection Summary:")
    print(f"- Sellers updated  : {updated_count}")
    print(f"- Sellers skipped  : {skipped_count}")
    print(f"- Sellers w/o addr : {no_address_count}")

if __name__ == '__main__':
    main()
