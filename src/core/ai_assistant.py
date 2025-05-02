import logging
import requests
import time
import os
from typing import List, Dict

logger = logging.getLogger("ai_assistant")

class AIAssistant:
    def __init__(self):
        self.api_key = os.environ.get(
            "OPENROUTER_API_KEY",
            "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"
        )

    def call_openrouter_with_retry(
        self,
        model: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.3,
        max_retries: int = 3
    ) -> str:
        """Call OpenRouter API with retry mechanism"""
        retries = 0
        while retries < max_retries:
            try:
                res = requests.post(
                    url="https://openrouter.ai/api/v1/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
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

    def get_oil_recommendation(self, vehicle_info: str, search_callback) -> str:
        """Get oil recommendations using OpenRouter AI"""
        try:
            recommendation_prompt = [
                {
                    "role": "system",
                    "content": """
                    Kamu adalah ahli oli motor dengan pengetahuan mendalam.
                    Berikan 3 rekomendasi oli yang paling cocok berdasarkan:
                    - Spesifikasi mesin
                    - Jenis penggunaan (harian/sport)
                    - Kondisi cuaca Indonesia
                    - Ketersediaan di pasaran

                    Format output harus:
                    1. [Merek] [Tipe] [SAE Grade]
                    2. [Merek] [Tipe] [SAE Grade]
                    3. [Merek] [Tipe] [SAE Grade]

                    Tanpa penjelasan tambahan.
                    """
                },
                {
                    "role": "user",
                    "content": f"Rekomendasi oli terbaik untuk {vehicle_info}"
                }
            ]

            # Get AI recommendations
            llm_response = self.call_openrouter_with_retry(
                "meta-llama/llama-4-scout:free",
                recommendation_prompt
            )

            # Parse recommendations and search products
            products = []
            for line in llm_response.split('\n'):
                if line.strip() and line[0].isdigit():
                    # Extract oil name and search
                    oil_spec = line.split('.')[1].strip()
                    results = search_callback(oil_spec)
                    if results:
                        products.append(results[0])

            # Format response with recommendations and available products
            response = [f"🏍️ Rekomendasi oli untuk {vehicle_info}:\n"]

            if products:
                for i, product in enumerate(products, 1):
                    response.extend([
                        f"{i}. {product['nama_barang']}",
                        f"   💰 Harga: Rp{product['harga']:,}",
                        ""
                    ])
                response.append("Ketik nomor produk untuk pesan.")
                return "\n".join(response), products
            else:
                response.append("❌ Maaf, produk tidak ditemukan.")
                return "\n".join(response), []

        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return "Maaf, terjadi kesalahan dalam memberikan rekomendasi.", []
