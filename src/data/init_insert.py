import psycopg2
import pandas as pd

# Load CSV
import os

# Dynamically resolve project root
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
csv_path = os.path.join(BASE_DIR, "data", "data_oli.csv")

df = pd.read_csv(csv_path)


# Rename columns to match table
df.columns = ['kode', 'nama_barang', 'stok', 'harga', 'satuan', 'kategori']

# Connect to your PostgreSQL database
conn = psycopg2.connect(
    dbname="whatsapp_bot_dev",
    user="postgres",
    password="Ayamgoreng1",     # <--- CHANGE THIS
    host="localhost",             # or your DB host
    port="5432"                   # default PostgreSQL port
)
cur = conn.cursor()

# Prepare and execute INSERT statements
for _, row in df.iterrows():
    try:
        cur.execute("""
            INSERT INTO products (kode, nama_barang, stok, harga, satuan, kategori)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (kode) DO NOTHING;
        """, (
            row['kode'],
            row['nama_barang'],
            int(row['stok']),
            int(row['harga']),
            str(row['satuan']),
            row['kategori']
        ))
    except Exception as e:
        print(f"Error inserting row {row['kode']}: {e}")

# Commit and close connection
conn.commit()
cur.close()
conn.close()
print("Data imported successfully.")
