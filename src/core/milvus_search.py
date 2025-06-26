import logging
from sentence_transformers import SentenceTransformer
from pymilvus import connections, Collection
from pathlib import Path
import sys
import os

# Constants
INVOICE_DIR = Path("public/invoices")
ORDER_DB_PATH = Path("milvus_orders.json")
embedding_model = os.getenv("EMBEDDING_MODEL")
milvus_collection_name = os.getenv("MILVUS_COLLECTION_NAME")
milvus_host = os.getenv("MILVUS_HOST")
milvus_port = os.getenv("MILVUS_PORT")
logs_path = Path("logs/milvus_search.log")

# Create invoice directory if not exists
os.makedirs(INVOICE_DIR, exist_ok=True)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler(logs_path), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("milvus_search")

def calculate_score(distance):
    """Convert distance to similarity score"""
    sim = 1 / (1 + distance)  # inverse of L2 distance
    return sim * 100  # scale to [0,100]

class MilvusSearch:
    def __init__(self):
        self.collection = None

        self.model = SentenceTransformer(embedding_model)
        logger.info('Embedding model loaded')
        self.connect_milvus()
        logger.info('Milvus connected')

    def connect_milvus(self):
        """Connect to Milvus server and load collection"""
        try:
            connections.connect(host=milvus_host, port=milvus_port)
            self.collection = Collection(milvus_collection_name)
            self.collection.load()
            logger.info("Connected to Milvus and collection loaded")
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            raise


    def search(self, query: str, category = None, limit = 5) -> list:
        """Search for similar products in Milvus, with fallback to exact name matching"""
        try:
            preprocessed_query = query.strip()
            embedding = self.model.encode(preprocessed_query).tolist()

            search_params = {
                "metric_type": "L2",
                "params": {"nprobe": 10}
            }
            if not category:
                results = self.collection.search(
                    data=[embedding],
                    anns_field="embedding",
                    param=search_params,
                    limit=limit,
                    output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
                )
            else:
                results = self.collection.search(
                    data=[embedding],
                    anns_field="embedding",
                    param=search_params,
                    limit=limit,
                    output_fields=["kode", "nama_barang", "harga", "stok", "kategori"],
                    expr=f"kategori == '{category}'"
                )

            hits = results[0]
            final_results = []

            for hit in hits:
                distance = hit.distance
                result = hit.entity
                similarity_score = calculate_score(distance)

                # Only show (Kosong) for out of stock items
                # stock_display = " (Kosong)" if result.get("stok", 0) == 0 else ""
                stock_display = ""

                final_results.append({
                    "kode": result.get("kode", ""),
                    "nama_barang": result.get("nama_barang", "") + stock_display,
                    "harga": result.get("harga", 0),
                    "stok": result.get("stok", 0),
                    "kategori": result.get("kategori", ""),
                    "similarity": min(similarity_score, 100.0)
                })

            # ✅ Fallback: if no good match (e.g. max score < 50)
            if len(final_results) == 0 or max(r["similarity"] for r in final_results) < 50:
                logger.info("🔁 Fallback: using exact name match with Milvus query()")
                fallback_hits = self.collection.query(
                    expr=f'nama_barang like "%{preprocessed_query}%"',
                    output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
                )
                for r in fallback_hits:
                    final_results.append({
                        "kode": r["kode"],
                        "nama_barang": r["nama_barang"],
                        "harga": r["harga"],
                        "stok": r["stok"],
                        "kategori": r["kategori"],
                        "similarity": 100.0  # treat fallback as perfect match
                    })

            return sorted(final_results, key=lambda x: -x["similarity"])

        except Exception as e:
            logger.error(f"Search failed: {e}")
            return []


    def close(self):
        """Close Milvus connection"""
        try:
            self.collection.release()
            connections.disconnect("default")
            logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error closing connection: {e}")
