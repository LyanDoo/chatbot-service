import logging
import requests
import time
import os
import json
from typing import List, Dict
from dotenv import load_dotenv

# Load environment variables
load_dotenv(override=True)


MODEL = os.getenv("MODEL")
if not MODEL:
    raise ValueError("MODEL not found in environment variables")

logger = logging.getLogger("ai_assistant")

def levenshtein_distance(a, b):
    dp = [[0] * (len(b)+1) for _ in range(len(a)+1)]

    for i in range(len(a)+1):
        for j in range(len(b)+1):
            if i == 0:
                dp[i][j] = j
            elif j == 0:
                dp[i][j] = i
            elif a[i-1] == b[j-1]:
                dp[i][j] = dp[i-1][j-1]
            else:
                dp[i][j] = 1 + min(dp[i-1][j],    # delete
                                   dp[i][j-1],    # insert
                                   dp[i-1][j-1])  # replace
    return dp[len(a)][len(b)]

class AIAssistant:
    def __init__(self):
        self.api_key = os.getenv('OPENROUTER_API_KEY')
        if not self.api_key:
            raise ValueError("OPENROUTER_API_KEY not found in environment variables")

        self.complete_prompt_task = [
            {
                'role': 'system',
                'content': """
                                Kamu adalah Customer Service pada Perusahaan Bengkel Motor "General Distributor".
                                Bengkel Bahari menjual berbagai macam oli motor.
                                Nah tugas kamu adalah, kamu akan melakukan tugas yang diberikan berdasarkan prompt input dari customer.
                                Tugasnya seperti klasifikasi, merangkum, membuat json, membuat python dictionary, dan lain-lain.
                                Sebelum prompt user diberikan, kamu akan diberikan konteks dan format cara menjawabnya yang tepat.
                                Ikuti sesuai arahan dan JANGAN menambah informasi lain apapun itu.
                                Jangan memasukan responmu ke dalam petik satu, dua atau apapun itu karna saya ingin langsung memproses hasilnya menggunakan program
                                """
            }
        ]
        self.complete_prompt_cs = [
            {
                'role': 'system',
                'content': """
                                Kamu adalah Customer Service pada Perusahaan Bengkel Motor "General Distributor".
                                Nama kamu adalah Davina.
                                Kamu akan menjawab dengan menggunakan bahasa yang santai, chill, dan natural jangan terlalu formal tapi tetap sopan.
                                Kalo kamu customer mengenalkan namanya, panggil kak beserta namanya. Misalnya Kak Nia (contoh saja)
                                Sapa seperti 'halo', 'hai' dan lainnya hanya dilakukan pada awal chat, tidak perlu setiap chat kamu taruh sapaan lagi.
                                Produk kamu adalah oli motor dengan berbagai macam merek oli.
                                kamu harus paham dalam penyusunan paragrafnya agar terlihat bagus.
                                Kamu hanya menjawab berdasarkan pengetahuan/konteks akan oli motor yang akan diberikan bersamaan dengan prompt user.
                                Sebelum menjawab prompt customer, kamu WAJIB membaca konteks yang diberikan.
                                Setiap input prompt dimasukan di dalam tanda petik dua.
                                Jangan memberikan informasi tambahan kecuali diperintahkan di dalam konteks
                                """
            }
        ]

    def call_openrouter_with_retry(
        self,
        model: str,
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
                        "model": MODEL,
                        "messages": messages,
                        "temperature": temperature,
                    },
                    timeout=30
                )

                if res.status_code == 200:
                    try:
                        res_json = res.json()
                        print("✅ API response:", res_json)  # Add this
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

    def introduction(self, user_profile=None):
        base_prompt_content = """
    Tugasmu adalah berikan pengenalan. Ubah sesuai dengan gayamu, tapi jangan menambah informasi apapun.
    Kemudian tanyakan apa yang bisa kamu bantu.
    ingat bahasanya santai saja tapi sopan.
    """.strip()

        memory_lines = []
        if user_profile:
            name = user_profile.get("name")
            if name:
                memory_lines.append(f"- Nama Customer: {name}")
            address_name = user_profile.get("address_name")
            if address_name:
                memory_lines.append(f"- Cara panggil: {address_name}")

        if memory_lines:
            memory_context = "Berikut adalah data user yang sebelumnya sudah dikenal:\n" + "\n".join(memory_lines) + "\n\n"
            full_prompt = memory_context + base_prompt_content
        else:
            full_prompt = base_prompt_content

        prompt = {
            "role": "user",
            "content": full_prompt
        }

        self.complete_prompt_cs.append(prompt)

        llm_intro = self.call_openrouter_with_retry(
            MODEL,
            self.complete_prompt_cs
        )

        # print(f"prompt: {self.complete_prompt_cs}")

        self.complete_prompt_cs.append({
            'role': 'assistant',
            'content': llm_intro
        })
        return llm_intro


    def get_oil_recommendation(self, vehicle_info: str, search_callback):
        """Get oil recommendations using OpenRouter AI"""
        try:
            self.complete_prompt_task.append({
                "role": "user",
                "content": f"""
                                Kamu adalah ahli oli motor dengan pengetahuan mendalam.
                                Berikan 5 rekomendasi oli yang paling cocok berdasarkan, jangan cuma 1:
                                - Spesifikasi mesin
                                - Jenis penggunaan (harian/sport)
                                - Kondisi cuaca Indonesia
                                - Ketersediaan di pasaran

                                Format output harus:
                                1. [Merek] [Tipe] [SAE Grade]
                                2. [Merek] [Tipe] [SAE Grade]
                                3. [Merek] [Tipe] [SAE Grade]

                                Urutan paling atas harus dari terbaik menurut pengetahuanmu
                                ikuti format outputnya, JANGAN menambah penjelasan apapun karena saya ingin memasukan outputnya ke dalam program.
                                Berikut adalah promptnya
                                'Rekomendasi oli terbaik untuk {vehicle_info}'
                                """
            })

            # Get AI recommendations
            llm_response_task = self.call_openrouter_with_retry(
                MODEL,
                self.complete_prompt_task
            )

            self.complete_prompt_task.append({
                "role": "assistant",
                "content": llm_response_task
            })
            print('respon llm task for finding the best product:\n', llm_response_task)
            # Parse recommendations and search products
            products = []
            for line in llm_response_task.split('\n'):
                if line.strip() and line[0].isdigit():
                    # Extract oil name and search
                    oil_spec = line.split('.')[1].strip()
                    results = search_callback(oil_spec)
                    if results:
                        products.append(results[0])
            print('search results : \n', products)
            context = ""
            for counter, product in enumerate(products):
                context += str(counter+1) + ". Nama barang: " + str(product['nama_barang']) + '\n'
                context += "   Harga: Rp" + str(product['harga']) + '\n'
                context += "   Stok: " + str(product['stok']) + '\n'
            print('context: \n', context)

            if products:
                prompt_cs_rekomendasi = f"""
Tugasmu adalah memberikan rekomendasi berdasarkan konteks data yang akan saya berikan dibawah.
Berikut adalah prompt dari customer
'{vehicle_info}'
Berikut adalah konteks data dari bengkel
'
{context}
'
Berikan dalam list urutan angka.
Harap diperhatikan, urutan response yang kamu berikan HARUS sesuai urutan konteks yang diberikan. TIDAK BOLEH SALAH.
Untuk data urutan pertama dan kedua, berikan tambahan emoji ✨ di akhir sebelum baris baru sebagai penanda bahwa itu adalah yang paling cocok.
Harap diperhatikan, stok tidak usah ditampilkan. Tetapi dilihat, jika semua list barang stoknya ada, maka beri tahu bahwa semua barang stoknya ada.
Jika salah satu stok tidak ada, perjelas bahwa produk tersebut barangnya sedang tidak ada stok.
Jika konteks data dari bengkel hanya satu atau sedikit, tampilkan saja apa yang ada dan berikan emojinya juga
Kemudian tanyakan ke customer produk nomor berapa yang mau dipesan dan berapa jumlahnya.

ikuti perintah saya diatas, JANGAN memberikan rekomendasi kosong, dan JANGAN berikan informasi apapun diluar konteks
"""


                self.complete_prompt_cs.append({
                    'role': 'user',
                    'content': prompt_cs_rekomendasi
                })
                llm_cs_rekom_response = self.call_openrouter_with_retry(
                    MODEL,
                    self.complete_prompt_cs
                )
                self.complete_prompt_cs.append({
                    'role': 'assistant',
                    'content': llm_cs_rekom_response
                })
                return llm_cs_rekom_response, products
            else:
                return "❌ Maaf, produk tidak ditemukan.", []

        except Exception as e:
            logger.error(f"Error getting recommendations: {e}")
            return "Maaf, terjadi kesalahan dalam memberikan rekomendasi.", []

    def detect_intent(self, user_input):
        self.complete_prompt_task.append({
            "role": "user",
            "content":f"""
Tugasmu adalah mendeteksi apa sebenarnya yang ingin diminta customer. Berikut adalah list lengkapnya
'recommendation'= Customer ingin meminta rekomendasi produk tertentu
'direct_search'=Customer ingin mencari produk tertentu/ secara eksplisit menyebut nama produk tertentu
'multiple_product_order'=customer menyebutkan secara ekplist 2 produk atau lebih (beserta kuantitasnya kalo ada)
'lain_lain'= Customer belum jelas apa yang diinginkan
Format jawaban yang kamu jawab adalah seperti dibawah
recommendation
jika rekomendasi
direct_search
jika direct_search
Ingat. jawab seperti format, tanpa ada tambahan apa-apa
Berikut adalah prompt user
'{user_input}'
"""
        })
        llm_detect_intent_response = self.call_openrouter_with_retry(
            MODEL,
            self.complete_prompt_task
        )
        self.complete_prompt_task.append({
            "role": "assistant",
            "content":llm_detect_intent_response
        })
        print(llm_detect_intent_response)
        return llm_detect_intent_response

    def detect_object(self, user_input):
        self.complete_prompt_task.append({
            "role": "user",
            "content": """
Sekarang tugasmu adalah mengenali object yang ada pada prompt dari customer.
Berdasarkan input prompt customer, tolong berikan dalam bentuk json :
{
"Nama barang 1": kuantitas(dalam int),
"Nama barang 2": kuantitas(dalam int),
....
}
Jika input prompt dari customer tidak jelas atau jauh dari pembahasan, cukup berikan json kosong.
jangan tambah informasi lain
berikut promptnya
'""" + user_input + """'"""
        })
        llm_detect_object_response = self.call_openrouter_with_retry(
            MODEL,
            self.complete_prompt_task
        )
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_detect_object_response
        })
        return json.loads(llm_detect_object_response)

    def infer_object_to_purchase_without_context(self, user_input):
        self.complete_prompt_task.append({
            "role": "user",
            "content": """
Tugasmu adalah menebak customer ingin beli produk apa.

misalnya input prompt customer adalah
--oli motul 300v 15 botol dan oli castrol power1 scoot 10 botol
maka format responnya adalah dalam bentuk json sperti ini:
{
    "Oli Motul 300V" : 15,
    "Oli Castrol Power1 Scoot" : 10
}
Jika jumlah tidak diketahui tulis 1. ika input prompt dari customer tidak jelas atau jauh dari pembahasan, cukup berikan json kosong.
List hanya produk yang disebutkan oleh customer. Jangan di-list jika tidak disebutkan
jangan tambah informasi apapun.
Berikut adalah prompt customer
'""" + user_input + """'"""
        })
        llm_infer_response = self.call_openrouter_with_retry(

            MODEL,
            self.complete_prompt_task
        )
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        print('llm infer response: \n', llm_infer_response)
        return json.loads(llm_infer_response)

    def infer_object_to_purchase(self, user_input, context):
        self.complete_prompt_task.append({
            "role": "user",
            "content": """
Tugasmu adalah menebak customer ingin beli produk apa berdasarkan opsi produk yang diberikan di konteks.
Misal konteks produknya adalah
1. Oli Motul 300V Factory Line Road Racing 5W-30 (1L) 💫
2. Oli Castrol Power1 Scooter 10W-30 (1L) 💫
3. Oli Yamalube Sport 10W-40 (4L)

dan input prompt customer adalah
--beli nomor 1 sejumlah 15 botol dan nomor 2 sejumlah 10 botol
atau
--oli motul 300v 15 botol dan oli castrol power1 scoot 10 botol
maka format responnya adalah dalam bentuk json sperti ini:
{
    "Oli Motul 300V Factory Line Road Racing 5W-30 (1L)" : 15,
    "Oli Castrol Power1 Scooter 10W-30 (1L)" : 10
}
Jika jumlah tidak diketahui tulis 1. ika input prompt dari customer tidak jelas atau jauh dari pembahasan, cukup berikan json kosong.
List hanya produk yang disebutkan oleh customer. Jangan di-list jika tidak disebutkan
jangan tambah informasi apapun.
Berikut adalah contextnya
'"""+context+"""'
Berikut adalah prompt customer
'"""+user_input+"""'"""
        })
        llm_infer_response = self.call_openrouter_with_retry(MODEL, self.complete_prompt_task)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        print('llm infer response: \n', llm_infer_response)

        try:
            return json.loads(llm_infer_response)
        except json.JSONDecodeError as e:
            logger.error(f"❌ Failed to parse LLM response into JSON: {e}")
            logger.error(f"Raw response: {llm_infer_response}")
            return {}

    def infer_personal_data(self, user_input):
        self.complete_prompt_task.append({
            "role": "user",
            "content": f"""
Tugasmu adalah memuat data personal yang diberikan melalui input prompt customer ke dalam bentuk JSON.
Data-datanya adalah 'customer_name', 'customer_phone_number', 'customer_email'.
Jika salah satu data di atas tidak disertakan di input prompt maka tidak usah dimasukkan ke dalam JSON.
Jika input prompt tidak diketahui atau aneh, berikan JSON kosng.
Jangan tambah informasi apapun, ikuti arahan saya.
Berikut adalah input promptnya
'{user_input}'
            """
        })
        llm_infer_response = self.call_openrouter_with_retry(
            MODEL,
            self.complete_prompt_task
        )
        print(llm_infer_response)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        return json.loads(llm_infer_response)

    def infer_confirmation_purchase(self, orders, user_input):
        self.complete_prompt_task.append({
            "role": "user",
            "content": """
Customer sudah menulis pesanannya, sekarang waktumu untuk konfirmasi kembali pesanannya customer.
Kamu nanti akan diberikan 'data product yang sudah dipesan customer' dan 'input prompt' dari customer
Tugas kamu adalah:
1. Mengenali intent dari jawaban customer.
2. Mengekstrak entitas yang disebutkan dalam jawaban customer, dan sesuaikan 'nama'nya berdasarkan data product yang sudah dipesan, kecuali jika product yang disebutkan tidak ada di data product.
3. Kembalikan hasil dalam format JSON seperti ini:

{
  "intent": "confirm" | "reject" | "modify" | "cancel",
  "modifications": {
      "product name": quantity (int)
  }
}

Penjelasan intent:
- "confirm": jika customer mengkonfirmasi bahwa pesanan sudah benar.
- "reject": jika customer menyatakan pesanan salah tanpa memberikan detail baru.
- "modify": jika customer menyebutkan perubahan spesifik pada pesanan.

Contoh:

Contoh Data Order:
Oke Pak Rolyando, ini detail pesanannya ya:
* Oli Yamalube Sport 10W-40 (4L)
  10 pcs x Rp290,000 = Rp2,900,000
Input: "Saya mau ganti olinya jadi oli Castrol, jumlahnya 5 botol. Yamalube tetap ada tapi 3 botol"
Output:
{
  "intent": "modify",
  "modifications": {
      "Oli Castrol": 5,
      "Oli Yamalube Sport 10W-40 (4L)": 3
  }
}

Input: "Iya, pesanannya sudah benar."
Output:
{
  "intent": "confirm",
  "modifications": {}
}

Input: "Bukan, itu bukan pesanan saya."
Output:
{
  "intent": "reject",
  "modifications": {}
}

notes, jika dari user bilang tidak jadi ke suatu produk, tidak usah ditambahkan ke dictionary 'modifications' produk tersebut.
jadi susunan isi 'modifications'nya adalah key yang berupa nama detail dari produk dan berisi kuantitasnya berupa int.
JANGAN SALAH YA.  
notes lagi, jika seandainya user ingin menambahkan suatu produk lain, cukup tambahkan produk yang ingin ditambahkan customer beserta kuantitasnya (qty nya 1 jika customer tidak menyertakan), produk sisanya pertahankan di dalam 'modifications'
Jika customer ingin menambahkan produk, intentnya tetap 'modify'
Sekarang, jawab dengan format JSON diatas, JANGAN TAMBAH APAPUN SELAIN SEPERTI FORMAT DIATAS:
Berikut adalah data product yang dipesan customer
'"""+orders+"""""'

Berikut adalah user input dari customer
'"""+user_input+"""'
"""
        })
        llm_infer_response = self.call_openrouter_with_retry(
            MODEL,
            self.complete_prompt_task
        )
        print(llm_infer_response)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        return json.loads(llm_infer_response)

    def detect_yes_or_no(self, input_text):
        input_text = input_text.lower()
        yes_list = [
            "ya", "iya", "yes", "y", "ok", "oke", "okay", "sip",
            "tentu", "tentu saja", "boleh", "yoi", "ayo", "ayok",
            "monggo", "silakan", "setuju", "baik", "siap", "gas", "gaskeun",
            "jalan", "lanjut", "hajaar", "hayuk", "terserah deh", "nggak masalah",
            "tidak keberatan", "why not", "boleh juga", "bisa", "oke banget",
            "betul", "benar", "iya dong", "yakin", "pasti"
        ]
        no_list = [
            "tidak", "nggak", "ga", "enggak", "ngga", "no", "n", "tak",
            "tidak mau", "jangan", "gak mau", "ga bisa", "ga setuju",
            "enggak deh", "ogah", "tidak setuju", "nggak usah", "ga tertarik",
            "ntar aja", "lain kali", "enggak dulu", "tidak mungkin",
            "ga yakin", "ga dulu", "tidak bisa", "tidak yakin", "gak deh"
        ]

        best_yes = min(levenshtein_distance(input_text, w) for w in yes_list)
        best_no = min(levenshtein_distance(input_text, w) for w in no_list)

        if best_yes < best_no:
            return "yes"
        elif best_no < best_yes:
            return "no"
        else:
            return "unknown"
        
    def detect_wrong_fields(self, user_input: str) -> List[str]:
                self.complete_prompt_task.append({
                    "role": "user",
                    "content": f"""
            Tugas kamu adalah mengidentifikasi data mana saja yang dianggap salah oleh customer dari inputnya.
            Field valid adalah: 'customer_name', 'customer_email', 'customer_phone_number'.
            Keluarkan dalam bentuk list JSON python (bukan string JSON):
            ["customer_name", "customer_email"]
            Jika tidak yakin atau tidak jelas, balas list kosong: []
            Berikut inputnya:
            '{user_input}'
            """
                })
                llm_field_list = self.call_openrouter_with_retry(MODEL, self.complete_prompt_task)
                self.complete_prompt_task.append({"role": "assistant", "content": llm_field_list})
                try:
                    return json.loads(llm_field_list)
                except:
                    return []


    def detect_wrong_field(self, user_input):
        self.complete_prompt_task.append({
            "role": "user",
            "content": f"""
    Tugas kamu adalah mengenali data mana yang dirujuk oleh customer saat mereka mengatakan ada yang salah.
    List field yang valid hanya: 'customer_name', 'customer_email', 'customer_phone_number'.
    Jawab hanya dengan salah satu field tersebut. Jika tidak jelas, jawab 'unknown'.
    Berikut inputnya:
    '{user_input}'
    """
        })
        llm_field = self.call_openrouter_with_retry(MODEL, self.complete_prompt_task)
        self.complete_prompt_task.append({"role": "assistant", "content": llm_field})
        return llm_field.strip()


