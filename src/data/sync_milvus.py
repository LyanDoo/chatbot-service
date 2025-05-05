from fastapi import FastAPI, HTTPException
from src.core.milvus_search import MilvusSearch
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import redis
import hashlib

redis_client = redis.Redis(host='localhost', port=6379, db=0)
app = FastAPI()
searcher = MilvusSearch()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class Product(BaseModel):
    kode: str
    nama_barang: str
    harga: int
    stok: int
    satuan: str  
    kategori: str

def get_product_hash(product: Product) -> str:
    content = f"{product.nama_barang}|{product.harga}|{product.stok}|{product.kategori}|{product.satuan}"
    return hashlib.md5(content.encode()).hexdigest()

@app.post("/sync")
def sync_product(product: Product):
    print("🔥 /sync endpoint HIT")
    try:
        print(f"Received product from Go: {product.model_dump()}")
        product_hash = get_product_hash(product)
        redis_key = f"product_hash:{product.kode}"
        previous_hash = redis_client.get(redis_key)

        if previous_hash and previous_hash.decode() == product_hash:
            print(f"No change detected for product: {product.nama_barang}, skipping sync.")
            return {"status": "skipped", "message": "No changes detected"}

        text = f"{product.nama_barang} - {product.kategori} - {product.satuan}"
        vector = searcher.model.encode(text).tolist()

        collection = searcher.collection
        collection.upsert([
            [product.kode],
            [product.nama_barang],
            [product.harga],
            [product.stok],
            [product.kategori],
            [vector]
        ])

        redis_client.set(redis_key, product_hash)
        print(f"Product synced: {product.nama_barang}")
        return {"status": "ok", "message": f"Product {product.nama_barang} embedded and stored"}

    except Exception as e:
        print(f"❌ Sync error for product {product.nama_barang if 'product' in locals() else 'unknown'}: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
def root():
    return {"message": "Milvus Sync API is running"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("sync_milvus:app", host="0.0.0.0", port=8000, reload=True)
