import pandas as pd
from tqdm import tqdm
# Install terlebih dahulu: pip install langchain-huggingface
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Milvus
from langchain.schema import Document

# Step 1: Baca data
print("Membaca file CSV...")
path = "data_oli.csv"
df = pd.read_csv(path)
df.columns = df.columns.str.strip()
print(f"CSV berhasil dibaca. Jumlah baris: {len(df)}")

# Step 2: Mapping status aktif ke teks
def konversi_status(angka):
    return "Ready" if angka == 1 else "Kosong"

# Step 3: Membuat dokumen dari setiap baris (dengan progress bar)
print("Memproses data menjadi dokumen...")
docs = []
metadatas = []

for _, row in tqdm(df.iterrows(), total=len(df), desc="Membuat dokumen"):
    teks_produk = f"""
    ID Produk: {row['Kode']}
    Nama Produk: {row['Nama Barang']}
    Harga: Rp{row['Harga']}
    Stok: {row['Stok']}
    Kategori: {row['Kategori']}
    """

    # Menyimpan metadata terpisah untuk pencarian yang lebih efisien
    metadata = {
        "kode": str(row['Kode']),
        "nama_barang": str(row['Nama Barang']),
        "harga": float(row['Harga']),
        "stok": int(row['Stok']),
        "kategori": str(row['Kategori'])
    }

    docs.append(Document(page_content=teks_produk.strip(), metadata=metadata))
    metadatas.append(metadata)

# Step 4: Siapkan model embedding
print("Memuat model embedding HuggingFace...")
embeddings = HuggingFaceEmbeddings(
    model_name="intfloat/multilingual-e5-base",
    encode_kwargs={"normalize_embeddings": True}
)
print("Model embedding siap.")

# Step 5: Buat Milvus collection
print("Membangun Milvus collection dari dokumen...")

# Konfigurasi koneksi Milvus
connection_args = {
    "host": "localhost",
    "port": "19530"  # Port default Milvus
}

# Buat dan simpan data ke Milvus
collection_name = "produk_oli"
vectorstore = Milvus.from_documents(
    docs,
    embeddings,
    collection_name=collection_name,
    connection_args=connection_args,
    drop_old=True  # Hapus collection lama jika sudah ada
)

print(f"Data berhasil disimpan ke collection Milvus '{collection_name}'.")
print("Proses selesai.")
