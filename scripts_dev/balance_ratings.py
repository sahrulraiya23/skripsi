import sqlite3
import random

def main():
    conn = sqlite3.connect('umkm_kendari.db')
    conn.row_factory = sqlite3.Row
    c = conn.cursor()

    # Get all buyers
    buyers = [r['id'] for r in c.execute("SELECT id FROM users WHERE role = 'buyer'").fetchall()]
    if not buyers:
        print("Error: No buyers found in database.")
        return

    # Get all categories
    categories = c.execute("SELECT id, nama FROM kategori").fetchall()
    cat_ids = [cat['id'] for cat in categories]

    # Map category_id -> list of product ids
    cat_to_prods = {}
    for cid in cat_ids:
        prods = [r['id'] for r in c.execute("SELECT id FROM produk WHERE kategori_id = ?", (cid,)).fetchall()]
        cat_to_prods[cid] = prods

    # Get existing ratings as a set of (user_id, produk_id)
    existing_ratings = set()
    rows = c.execute("SELECT user_id, produk_id FROM ratings").fetchall()
    for row in rows:
        existing_ratings.add((row['user_id'], row['produk_id']))

    # Target ratings count per category
    TARGET_COUNT = 250

    print("Balancing ratings per category...")
    for cat in categories:
        cid = cat['id']
        cname = cat['nama']
        prods = cat_to_prods[cid]

        if not prods:
            print(f"Skipping category '{cname}' because it has no products.")
            continue

        # Count current ratings for this category
        current_count = c.execute("""
            SELECT COUNT(r.id) as cnt
            FROM ratings r
            JOIN produk p ON r.produk_id = p.id
            WHERE p.kategori_id = ?
        """, (cid,)).fetchone()['cnt']

        print(f"Category '{cname}': current ratings = {current_count}")

        needed = TARGET_COUNT - current_count
        if needed <= 0:
            print(f"  Category '{cname}' already has {current_count} ratings. No additions needed.")
            continue

        added = 0
        max_attempts = needed * 20
        attempts = 0

        while added < needed and attempts < max_attempts:
            attempts += 1
            buyer_id = random.choice(buyers)
            produk_id = random.choice(prods)

            if (buyer_id, produk_id) not in existing_ratings:
                # Generate rating score (3, 4, or 5)
                score = random.choice([3, 4, 4, 5, 5])
                review_texts = ["Bagus sekali!", "Sangat puas dengan produk ini.", "Rekomendasi untuk dibeli.", "Kualitas baik.", "Sesuai deskripsi.", "Pengiriman cepat.", "Pelayanan ramah."]
                review = random.choice(review_texts)

                c.execute(
                    "INSERT INTO ratings (user_id, produk_id, score, review) VALUES (?, ?, ?, ?)",
                    (buyer_id, produk_id, score, review)
                )
                existing_ratings.add((buyer_id, produk_id))
                added += 1

        print(f"  Added {added} ratings to '{cname}' (Total now: {current_count + added})")

    conn.commit()
    conn.close()
    print("Database balancing completed!")

if __name__ == '__main__':
    main()
