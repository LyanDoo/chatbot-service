from pymilvus import Collection, connections
from sentence_transformers import SentenceTransformer
import logging
import re

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("search.log"), logging.StreamHandler()]
)
logger = logging.getLogger("milvus_search")

class MilvusSearch:
    def __init__(self):
        self.model = SentenceTransformer('intfloat/multilingual-e5-base')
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

    def calculate_score(self, distance):
        """Convert distance to similarity score"""
        sim = 1 / (1 + distance)  # inverse of L2 distance
        return sim * 100  # scale to [0,100]

    def search(self, query: str) -> list:
        """Search for similar products in Milvus, with fallback to exact name matching"""
        try:
            preprocessed_query = query.strip()
            embedding = self.model.encode(preprocessed_query).tolist()

            search_params = {
                "metric_type": "L2",
                "params": {"nprobe": 10}
            }

            results = self.collection.search(
                data=[embedding],
                anns_field="embedding",
                param=search_params,
                limit=5,
                output_fields=["kode", "nama_barang", "harga", "stok", "kategori"]
            )

            hits = results[0]
            final_results = []

            for hit in hits:
                distance = hit.distance
                result = hit.entity
                similarity_score = self.calculate_score(distance)

                # Boost if keyword match
                if preprocessed_query.lower() in result.get("nama_barang", "").lower():
                    similarity_score += 25

                final_results.append({
                    "kode": result.get("kode", ""),
                    "nama_barang": result.get("nama_barang", ""),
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

