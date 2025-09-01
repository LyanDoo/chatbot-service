import pandas as pd
from pathlib import Path
from tqdm import tqdm
from sentence_transformers import SentenceTransformer
from pymilvus import connections, FieldSchema, CollectionSchema, DataType, Collection, list_collections

def init_dummy_data():
    # Step 1: Connect to Milvus
    print("🔌 Connecting to Milvus...")
    connections.connect(host='localhost', port='19530')

    collection_name = "produk"
    path_data = Path('data/data_produk.csv')

    # Step 2: Delete collection if exists
    if collection_name in list_collections():
        print(f"⚠️ Dropping old collection '{collection_name}'...")
        Collection(name=collection_name).drop()

    # Step 3: Define schema
    print("📐 Creating schema...")
    fields = [
        FieldSchema(name="kode", dtype=DataType.VARCHAR, max_length=64, is_primary=True, auto_id=False),
        FieldSchema(name="nama_barang", dtype=DataType.VARCHAR, max_length=256),
        FieldSchema(name="harga", dtype=DataType.INT64),
        FieldSchema(name="stok", dtype=DataType.INT64),
        FieldSchema(name="kategori", dtype=DataType.VARCHAR, max_length=64),
        FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=768)
    ]

    schema = CollectionSchema(fields, description="Produk dengan vector embedding")
    collection = Collection(name=collection_name, schema=schema)
    print(f"✅ Collection '{collection_name}' created.")

    # Step 4: Create index for ANN search
    print("⚙️  Creating index on embedding...")
    index_params = {
        "index_type": "IVF_FLAT",
        "metric_type": "L2",
        "params": {"nlist": 128}
    }
    collection.create_index(field_name="embedding", index_params=index_params)

    # Step 5: Read CSV and encode
    print("📄 Reading CSV...")
    print(Path.cwd())
    df = pd.read_csv(path_data)  # absolute path
    df.columns = df.columns.str.strip()

    print("📦 Loading embedding model...")
    model = SentenceTransformer('intfloat/multilingual-e5-base')

    print("🧠 Encoding and inserting data to Milvus...")
    records = {
        "kode": [],
        "nama_barang": [],
        "harga": [],
        "stok": [],
        "kategori": [],
        "embedding": []
    }

    for _, row in tqdm(df.iterrows(), total=len(df), desc="Processing rows"):
        nama_produk = str(row["Nama Barang"])
        embedding = model.encode(nama_produk)

        records["kode"].append(str(row["Kode"]))
        records["nama_barang"].append(nama_produk)
        records["harga"].append(int(row["Harga"]))
        records["stok"].append(int(row["Stok"]))
        records["kategori"].append(str(row["Kategori"]))
        records["embedding"].append(embedding.tolist())


    collection.insert([
        records["kode"],
        records["nama_barang"],
        records["harga"],
        records["stok"],
        records["kategori"],
        records["embedding"]
    ])

    collection.flush()
    collection.load()

    print(f"✅ Inserted {len(df)} products into collection '{collection_name}'.")

if __name__ == "__main__":
    init_dummy_data()