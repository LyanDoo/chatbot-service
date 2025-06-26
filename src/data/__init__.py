import pandas as pd
from pathlib import Path

produk_df = pd.read_csv(Path("data/data_produk.csv"))
kategori_produk = produk_df['Kategori'].unique()

print('Inisialisasi produk selesai')