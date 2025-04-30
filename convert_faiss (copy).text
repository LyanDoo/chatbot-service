import pandas as pd
from tqdm import tqdm
from langchain_huggingface import HuggingFaceEmbeddings  # Gunakan impor yang baru
from langchain_community.vectorstores import FAISS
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
for _, row in tqdm(df.iterrows(), total=len(df), desc="Membuat dokumen"):
    teks_produk = f"""
    ID Produk: {row['Kode']}
    Nama Produk: {row['Nama Barang']}
    Harga: Rp{row['Harga']}
    Stok: {row['Stok']}
    Kategori: {row['Kategori']}
    """
    docs.append(Document(page_content=teks_produk.strip()))

# Step 4: Siapkan model embedding
print("Memuat model embedding HuggingFace...")
embeddings = HuggingFaceEmbeddings(
    model_name="intfloat/multilingual-e5-base",
    encode_kwargs={"normalize_embeddings": True}
)
print("Model embedding siap.")

# Step 5: Buat FAISS index
print("Membangun FAISS index dari dokumen...")
vectorstore = FAISS.from_documents(docs, embeddings)
print("FAISS index berhasil dibuat.")

# Step 6: Simpan FAISS index
print("Menyimpan FAISS index ke folder 'faiss_index_produk'...")
vectorstore.save_local("faiss_index_produk")
print("FAISS index berhasil disimpan.")
print("Proses selesai.")
