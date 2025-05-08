import logging
import requests
import time
import os
from sentence_transformers import SentenceTransformer
from pymilvus import connections, Collection
from typing import List, Dict

logger = logging.getLogger("milvus_search")

OPENROUTER_API_KEY = os.environ.get(
    "OPENROUTER_API_KEY",
    # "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"
    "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"
)

class KnowledgeBase:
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

    def search_similar_items(self, query):
        """Search for similar products in Milvus, with fallback to exact name matching"""
        try:
            # print(query)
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



def call_openrouter_with_retry(
        model:str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_retries: int = 10
) -> str:
    """Call OpenRouter API with retry mechanism"""
    retries = 0
    while retries < max_retries:
        try:
            res = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json",
                    "HTTP-Referer": "https://yourdomain.com",
                    "X-Title": "Chatbot Spare Parts",
                },
                json={
                    "model": model,
                    "messages": messages,
                    "temperature": temperature,
                },
                timeout=30
            )

            if res.status_code == 200:
                return res.json()["choices"][0]["message"]["content"]
            else:
                logger.error(f"API Error: {res.status_code} - {res.text}")
                retries += 1
                time.sleep(1)
        except Exception as e:
            logger.error(f"Error calling API: {e}")
            retries += 1
            time.sleep(1)

    return "❌ Maaf, terjadi kesalahan sistem. Silakan coba lagi."

if __name__ == "__main__":
    # Configure logging

    call_openrouter_with_retry(
        model='meta-llama/llama-4-scout:free',
    )
