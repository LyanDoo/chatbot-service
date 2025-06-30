from typing import List, Dict
from openai import OpenAI
import os
import sys
import requests
import logging
import time

logger = logging.getLogger("ai_assistant")
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/ai_assistant.log"), logging.StreamHandler(sys.stdout)]
)

class LLM():
    def __init__(self, model):
        self.model = model
        self.model_usage = {
            'input_tokens': 0,
            'output_tokens': 0,
            'total_tokens': 0,
            'cost': 0
        }
        self.api_key = os.getenv('OPENROUTER_API_KEY')
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables")
        if self.model == "meta-llama/llama-4-scout:free" or self.model == "meta-llama/llama-4-maverick:free":
            self.prompt = self.call_openrouter_with_retry
        else:
            self.client = OpenAI(
                base_url="http://localhost:8000/v1",
                api_key="EMPTY"
            )
            self.prompt = self.call_local_llm

    def call_openrouter_with_retry(
        self,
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
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json",
                        "HTTP-Referer": "https://yourdomain.com",
                        "X-Title": "Chatbot Spare Parts",
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": temperature,
                        "usage": {
                            "include": True
                        }
                    },
                    timeout=30
                )

                if res.status_code == 200:
                    try:
                        res_json = res.json()
                        print("✅ API response:", res_json)  # Add this
                        self.model_usage['input_tokens'] += res_json['usage']['prompt_tokens']
                        self.model_usage['output_tokens'] += res_json['usage']['completion_tokens']
                        self.model_usage['total_tokens'] += res_json['usage']['total_tokens']
                        self.model_usage['cost'] += res_json['usage']['cost']
                        return res_json["choices"][0]["message"]["content"]
                    except Exception as e:
                        logger.error(f"Unexpected response format: {res.json()}")
                        raise
                else:
                    logger.error(f"API Error: {res.status_code} - {res.text}")

            except Exception as e:
                logger.error(f"Error calling API: {e}")
                print(f'api key: {self.api_key}')
                retries += 1
                time.sleep(1)

        return "❌ Maaf, terjadi kesalahan sistem. Silakan coba lagi."

    def call_local_llm(self,
        messages: List[Dict[str, str]],
        max_tokens=3000,
        temperature: float = 0.7,
    ):
        try:
            completion = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
            )
            response = completion.choices[0].message.content
            self.model_usage['input_tokens'] += completion.usage.prompt_tokens
            self.model_usage['output_tokens'] += completion.usage.completion_tokens
            self.model_usage['total_tokens'] += completion.usage.total_tokens
            # Tidak ada penambahan cost karena menggunakan LLM Local
            logger.info("LLM Successful")
            print(f"LLM Response : {response}")
            return response
        except Exception as e:
            print(f"Error: {e}")
            logger.error(f"LLM Error: {e}")
            print("Pastikan server vLLM berjalan dan model yang kamu pilih kompatibel.")