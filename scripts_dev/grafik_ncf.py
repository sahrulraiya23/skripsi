import matplotlib.pyplot as plt
import numpy as np

# Data
k_values = [3, 5, 10]
hr = [0.5385, 0.6923, 0.7692]
ndcg = [0.3864, 0.4460, 0.4691]

# Posisi batang
x = np.arange(len(k_values))
width = 0.35

# Membuat grafik
plt.figure(figsize=(10, 6))
bars1 = plt.bar(x - width/2, hr, width, label='HR@K')
bars2 = plt.bar(x + width/2, ndcg, width, label='NDCG@K')

# Judul dan label
plt.title('Hasil Pengujian Algoritma NCF', fontsize=14, fontweight='bold')
plt.suptitle('Perbandingan nilai HR@K dan NDCG@K pada beberapa nilai K.',
             fontsize=10, y=0.93, color='gray')

plt.xlabel('K')
plt.ylabel('Score')
plt.xticks(x, k_values)
plt.ylim(0, 1.0)

# Grid
plt.grid(axis='y', linestyle='--', alpha=0.5)

# Legend
plt.legend()

# Menampilkan nilai di atas batang
for bar in bars1:
    height = bar.get_height()
    plt.text(bar.get_x() + bar.get_width()/2, height + 0.02,
             f'{height:.4f}', ha='center', va='bottom',
             fontsize=10, fontweight='bold')

for bar in bars2:
    height = bar.get_height()
    plt.text(bar.get_x() + bar.get_width()/2, height + 0.02,
             f'{height:.4f}', ha='center', va='bottom',
             fontsize=10, fontweight='bold')

plt.tight_layout()
plt.savefig('grafik_ncf.png', dpi=300, bbox_inches='tight')
plt.show()