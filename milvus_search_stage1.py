from pymilvus import Collection, connections
from sentence_transformers import SentenceTransformer
import logging
from datetime import datetime
import re
import numpy as np


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %name%s - %levelname%s - %message%s',
    handlers=[logging.FileHandler("search.log"), logging.StreamHandler()]
)
logger = logging.getLogger("milvus_search")

class MilvusSearch:
    def __init__(self):
        self.model = SentenceTransformer('sentence-transformers/paraphrase-multilingual-mpnet-base-v2')
        self.connect_milvus()

    def connect_milvus(self):
        """Connect to Milvus server and load collection"""
        try:
            connections.connect(host='localhost', port='19530')
            self.collection = Collection("produk_oli")
            self.collection.load()
            logger.info("Connected to Milvus and collection loaded")
        except Exception as e:
            logger.error(f"Failed to connect to Milvus: {e}")
            raise

    def preprocess_query(self, query: str) -> str:
        """Preprocess search query"""
        query = query.lower().strip()
        replacements = {
            'oli': 'oil',
            'minyak': 'oil',
            'pelumas': 'oil',
            'shell': 'shell',
            'pertamina': 'pertamina',
            'motul': 'motul',
            'matic': 'automatic',
            'motor': 'motorcycle',
            'mobil': 'car'
        }
        for old, new in replacements.items():
            query = re.sub(r'\b' + old + r'\b', new, query)
        return query

    def calculate_score(self, distance):
      # e.g. linear decay from 0→max_dist
      max_dist = 5.0
      sim = max(0.0, (max_dist - distance) / max_dist)
      return sim * 100  # now ∈ [0,100]


    def search(self, query, top_k=5, α=0.7):
        processed = self.preprocess_query(query)
        vec = self.model.encode([processed])[0]
        vec = vec / np.linalg.norm(vec)
        # 1) vector search
        hits = self.collection.search(
            data=[vec.tolist()],
            anns_field="vector",
            param={"metric_type":"L2", "params":{"ef":128}},
            limit=top_k*5,
            output_fields=["kode","nama_barang","harga","stok","kategori"]
        )
        # 2) build candidates with sim + lex score
        q_toks = set(processed.split())
        candidates = []
        for batch in hits:
          for hit in batch:
              sim       = max(0.0, hit.score) * 100
              name      = hit.entity.get("nama_barang")
              name_toks = set(name.lower().split())
              lex       = (len(q_toks & name_toks) / len(q_toks)) * 100
              score     = α*sim + (1-α)*lex

              candidates.append({
                  "kode":        hit.entity.get("kode"),
                  "nama_barang": name,
                  "harga":       hit.entity.get("harga"),
                  "stok":        hit.entity.get("stok"),
                  "kategori":    hit.entity.get("kategori"),
                  "similarity":  sim,
                  "lexical":     lex,
                  "score":       score
              })

        # 3) final sort & top-K
        candidates.sort(key=lambda x: x["score"], reverse=True)
        return candidates[:top_k]



    def display_results(self, results: list):
        """Display search results"""
        if not results:
            print("\n❌ No matching products found.")
            return

        print("\n=== Search Results ===")
        print("=" * 80)

        for i, result in enumerate(results, 1):
            print(f"\n📌 Result {i} (Match: {result['similarity']:.1f}%)")
            print(f"   {'Kode':<10}: {result['kode']}")
            print(f"   {'Nama':<10}: {result['nama_barang']}")
            print(f"   {'Harga':<10}: Rp{result['harga']:,}")
            print(f"   {'Stok':<10}: {result['stok']}")
            print(f"   {'Kategori':<10}: {result['kategori']}")

        print("\n" + "=" * 80)

    def close(self):
        """Close Milvus connection"""
        try:
            self.collection.release()
            connections.disconnect("default")
            logger.info("Milvus connection closed")
        except Exception as e:
            logger.error(f"Error closing connection: {e}")

def main():
    searcher = MilvusSearch()
    print("\n🔍 Milvus Product Search")
    print("💡 Tips: Be specific with brand names and product types")
    print("Type 'exit' to quit\n")

    try:
        while True:
            query = input("🔎 Enter search query: ").strip()

            if query.lower() == 'exit':
                break

            if query:
                results = searcher.search(query)
                searcher.display_results(results)
            else:
                print("⚠️ Please enter a valid query")

    finally:
        searcher.close()
        print("\n👋 Search session ended")

if __name__ == "__main__":
    main()
