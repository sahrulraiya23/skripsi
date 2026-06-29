import sqlite3
import pandas as pd
from datetime import datetime

def main():
    conn = sqlite3.connect('umkm_kendari.db')
    
    query = '''
        SELECT 
            p.id            AS [ID Produk],
            p.nama          AS [Nama Produk],
            p.deskripsi     AS [Deskripsi],
            p.harga         AS [Harga (Rp)],
            p.stok          AS [Stok],
            CASE 
                WHEN p.tersedia = 1 AND p.stok > 0 THEN 'Tersedia' 
                ELSE 'Habis' 
            END             AS [Status Ketersediaan],
            p.kecamatan     AS [Kecamatan],
            k.nama          AS [Kategori],
            u.nama_lengkap  AS [Nama UMKM (Seller)],
            u.no_telepon    AS [No. Telepon / WA],
            ROUND(COALESCE(AVG(r.score), 0), 1) AS [Rating Rata-rata],
            COUNT(r.id)     AS [Total Ulasan],
            p.created_at    AS [Tanggal Dibuat]
        FROM produk p
        LEFT JOIN kategori k ON p.kategori_id = k.id
        LEFT JOIN users u    ON p.seller_id = u.id
        LEFT JOIN ratings r  ON p.id = r.produk_id
        GROUP BY p.id
        ORDER BY u.nama_lengkap, p.nama ASC
    '''
    
    print("Membaca data dari database...")
    df = pd.read_sql_query(query, conn)
    
    # Simpan ke Excel
    output_filename = 'Data_Produk_UMKM_Kendari.xlsx'
    print(f"Mengekspor {len(df)} produk ke {output_filename}...")
    
    # Gunakan ExcelWriter untuk memberikan format sederhana agar terlihat rapi
    with pd.ExcelWriter(output_filename, engine='openpyxl') as writer:
        df.to_excel(writer, sheet_name='Data Produk', index=False)
        
        # Berikan styling otomatis lebar kolom
        workbook = writer.book
        worksheet = writer.sheets['Data Produk']
        for col in worksheet.columns:
            max_len = max(len(str(val or '')) for val in col)
            col_letter = col[0].column_letter
            worksheet.column_dimensions[col_letter].width = max(max_len + 3, 10)
            
    print("Ekspor selesai dengan sukses! [SELESAI]")
    conn.close()

if __name__ == '__main__':
    main()
