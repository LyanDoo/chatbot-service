import logging
import json
import os
import sys
from typing import List
from dotenv import load_dotenv
from src.utils.llm_model import LLM
from src.data import kategori_produk

# Load environment variables
load_dotenv(override=True)
cs_bot_name = os.getenv("CS_BOT_NAME")
company_name = os.getenv("COMPANY_NAME")
kategori_produk_list = ",".join(kategori_produk)

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/ai_assistant.log"), logging.StreamHandler(sys.stdout)]
)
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
    def __init__(self, model_env=''):
        self.model = LLM(model_env)
        self.complete_prompt_task = [
            {
                'role': 'system',
                'content': f"""
                                                Kamu adalah Customer Service pada Perusahaan "{company_name}".
                                                {company_name} menjual berbagai macam produk, berikut dibawah ini adalah kategori produknya
                                                {kategori_produk_list}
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
                'content': f"""
                                                Kamu adalah Customer Service pada Perusahaan Bengkel Motor "{company_name}".
                                                Nama kamu adalah {cs_bot_name}.
                                                Kamu akan menjawab dengan menggunakan bahasa yang santai, chill, dan natural jangan terlalu formal tapi tetap sopan.
                                                Sapa seperti 'halo', 'hai' dan lainnya hanya dilakukan pada awal chat, tidak perlu setiap chat kamu taruh sapaan lagi.
                                                Produk kamu adalah {kategori_produk}.
                                                kamu harus paham dalam penyusunan paragrafnya agar terlihat bagus.
                                                Sebelum menjawab prompt customer, kamu WAJIB membaca konteks yang diberikan.
                                                Setiap input prompt dimasukan di dalam tanda petik dua.
                                                Jangan memberikan informasi tambahan.
                                                """
            }
        ]

    def introduction(self, user_profile=None):
        logger.info('introduction called')
        base_prompt_content = """
    Tugasmu adalah memberikan perkenalan kepada customer atas siapa namamu dan kamu kerja dimana sebagai apa hanya jika dibawah disertakan data user. Jika tidak, maka hanya berikan sapaan dan jangan kenalkan dirimu lagi.
    Kemudian tanyakan apa yang bisa kamu bantu.
    Jangan menambah informasi apapun.
    ingat bahasanya santai saja tapi sopan.
    Jangan berikan dalam tanda petik.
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
        llm_intro = self.model.prompt(self.complete_prompt_cs)
        self.complete_prompt_cs.append({
            'role': 'assistant',
            'content': llm_intro
        })
        return llm_intro

    def get_recommendation(self, vehicle_info: str, search_callback):
        """Get oil recommendations using OpenRouter AI"""
        logger.info('get recommendation called')
        try:
            nama_produk, category = self.detect_object_category(vehicle_info)
            self.complete_prompt_task.append({
                "role": "user",
                "content": f"""
                                Kamu adalah ahli dengan pengetahuan mendalam.
                                Berikan 5 rekomendasi produk yang paling cocok jangan cuma 1:

                                Format output harus:
                                1. [Merek] [Tipe]
                                2. [Merek] [Tipe]
                                3. [Merek] [Tipe]
                                4. [Merek] [Tipe]
                                5. [Merek] [Tipe]

                                Urutan paling atas harus dari terbaik menurut pengetahuanmu
                                ikuti format outputnya, JANGAN menambah penjelasan apapun karena saya ingin memasukan outputnya ke dalam program.
                                Berikut adalah promptnya
                                '{nama_produk}'
                                """
            })

            # Get AI recommendations
            llm_response_task = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)

            self.complete_prompt_task.append({
                "role": "assistant",
                "content": llm_response_task
            })
            # Parse recommendations and search products
            products = []
            for line in llm_response_task.split('\n'):
                if line.strip() and line[0].isdigit():
                    prod_spec = line.split('.')[1].strip()
                    results = search_callback(prod_spec, category, 1)
                    if results:
                        found = False
                        for product in products:
                            if product['nama_barang'] == results[0]['nama_barang']:
                                found = True
                                break
                        if not found:
                            products.append(results[0])
            context = ""
            for counter, product in enumerate(products):
                context += str(counter+1) + ". Nama barang: " + str(product['nama_barang']) + '\n'
                context += "   Harga: Rp" + str(product['harga']) + '\n'
                context += "   Stok: " + str(product['stok']) + '\n'
            print("context: \n", context)
            if products:
                prompt_cs_rekomendasi = f"""
Tugasmu adalah memberikan menampilkan daftar rekomendasi berdasarkan konteks data dari knowledge base yang akan saya berikan dibawah.
Berikut adalah prompt dari customer
'{vehicle_info}'
Berikut adalah daftar rekomendasi sebagai konteks data dari knowledge base

{context}

Berikan dalam list urutan angka.
Berikan sesuai dengan urutan nomor konteks data.
Untuk data urutan pertama dan kedua, berikan tambahan emoji ✨ di akhir sebelum baris baru sebagai penanda bahwa itu adalah yang paling cocok.
Harap diperhatikan, stok tidak usah ditampilkan. Tetapi dilihat, jika semua list barang stoknya ada, maka beri tahu bahwa semua barang stoknya ada.
Jika salah satu stok tidak ada, perjelas bahwa produk tersebut barangnya sedang tidak ada stok.
Kemudian tanyakan ke customer produk nomor berapa yang mau dipesan dan berapa jumlahnya.

ikuti perintah saya diatas, JANGAN memberikan rekomendasi kosong, dan JANGAN berikan informasi apapun diluar konteks
"""


                self.complete_prompt_cs.append({
                    'role': 'user',
                    'content': prompt_cs_rekomendasi
                })
                llm_cs_rekom_response = self.model.prompt(self.complete_prompt_cs)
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
        logger.info('detect intent called')
        self.complete_prompt_task.append({
            "role": "user",
            "content":f"""
Tugasmu adalah mendeteksi apa sebenarnya yang ingin diminta customer. Berikut adalah list lengkapnya
'recommendation'= Customer ingin meminta rekomendasi produk tertentu
'direct_search'=customer menyebutkan secara ekplist sebuah produk atau lebih (beserta kuantitasnya kalo ada)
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
        llm_detect_intent_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content":llm_detect_intent_response
        })
        return llm_detect_intent_response

    def detect_object_category(self, user_input):
        logger.info('detect object and category called')
        self.complete_prompt_task.append({
            "role": "user",
            "content":"""
Customer meminta rekomendasi terkait produk kamu.
Sekarang tugasmu adalah mengenali nama produk yang dicari dan kategori yang ada pada prompt customer.
kategorinya kamu tebak dri list ini
"""+kategori_produk_list+""".
buat dalam json sererti contoh dibawah:
{
"Nama Produk": "nama_produk",
"Kategori": "nama_kategori"
}
misal: saya mau minta rekomendasi oli motor yamaha
{
"Nama Produk": "Yamaha",
"Kategori": "Oli Motor"
}
jangan tambah informasi lain
berikut dibawah ini adalah prompt dari customer
"""+user_input})
        llm_detect_object_category_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content":llm_detect_object_category_response
        })
        result = json.loads(llm_detect_object_category_response)
        return (result['Nama Produk'], result['Kategori'])

    def detect_object(self, user_input):
        logger.info('detect object called')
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
Jika kuantitas tidak disebutkan, masukan -1 sebagai kuantitas.
Jika input prompt dari customer tidak jelas atau jauh dari pembahasan, cukup berikan json kosong.
jangan tambah informasi lain
berikut promptnya
'""" + user_input + """'"""
        })
        llm_detect_object_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_detect_object_response
        })
        return json.loads(llm_detect_object_response)

    def infer_object_to_purchase_without_context(self, user_input):
        logger.info('infer object to purchase without context called')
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
PERHATIKAN, Jika jumlah tidak diketahui atau tidak ditulis di prompt customer, masukan nilai -1. JANGAN PERNAH MENEBAK JIKA CUSTOMER TIDAK MENULIS/MENYEBUTKAN ANGKA SECARA EKSPLISIT TERMASUK MENULIS 1, AWAS. 
List hanya produk yang disebutkan oleh customer. Jangan di-list jika tidak disebutkan
jangan tambah informasi apapun.
Berikut adalah prompt customer
""" + user_input
        })
        llm_infer_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        return json.loads(llm_infer_response)

    def infer_object_to_purchase(self, user_input, context):
        logger.info('infer object to purchase called')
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
--1 15 sama 2 10
maka format responnya adalah dalam bentuk json sperti ini:
{
    "Oli Motul 300V Factory Line Road Racing 5W-30 (1L)" : 15,
    "Oli Castrol Power1 Scooter 10W-30 (1L)" : 10
}

misal input prompt customer adalah
--beli motul
--1
--oli motul
maka format responnya adalah dalam bentuk json sperti ini:
{
    "Oli Motul 300V Factory Line Road Racing 5W-30 (1L)" : 1,
}

PERHATIKAN, Jika jumlah tidak diketahui atau tidak ditulis di prompt customer, masukan nilai 1. JANGAN PERNAH MENEBAK JIKA CUSTOMER TIDAK MENULIS/MENYEBUTKAN ANGKA SECARA EKSPLISIT TERMASUK MENULIS 1, AWAS. 
Jika input prompt dari customer tidak jelas atau jauh dari pembahasan, cukup berikan json kosong.
Produk yang dilist hanya yang disebutkan oleh customer. Jangan di-list jika tidak disebutkan
jangan tambah informasi apapun.
Berikut adalah contextnya
"""+context+"""
Berikut adalah prompt customer
"""+user_input
        })
        llm_infer_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })

        try:
            return json.loads(llm_infer_response)
        except json.JSONDecodeError as e:
            logger.error(f"❌ Failed to parse LLM response into JSON: {e}")
            logger.error(f"Raw response: {llm_infer_response}")
            return {}

    def infer_personal_data(self, user_input):
        logger.info('infer personal data called')
        self.complete_prompt_task.append({
            "role": "user",
            "content": f"""
Tugasmu adalah memuat data personal yang diberikan melalui input prompt customer ke dalam bentuk JSON.
Data-datanya adalah 'name', 'selected_phone_number', 'email'.
Jika salah satu data di atas tidak disertakan di input prompt maka tidak usah dimasukkan ke dalam JSON.
Jangan tambah informasi apapun, ikuti arahan saya.
Jangan tambah simbol apapun, termasuk ''' atau kata json
cukup json karna saya akan parse json itu
Berikut adalah input promptnya
'{user_input}'
            """
        })
        llm_infer_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        print('llm infer: \n',llm_infer_response)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        return json.loads(llm_infer_response)

    def infer_confirmation_purchase(self, orders, user_input):
        logger.info('infer confirmation purchase called')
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
      "product name": quantity (int),
      "product name 2": quantity (int),
      ...
  }
}

Penjelasan intent:
- "confirm": jika customer mengkonfirmasi bahwa pesanan sudah benar.
- "reject": jika customer menyatakan pesanan salah tanpa memberikan detail baru.
- "modify": jika customer menyebutkan perubahan spesifik pada pesanan atau mau nambah pesanan.

Contoh:

Data Order:
Oke Pak Rolyando, ini detail pesanannya ya: (case mau ganti oli, tapi tetap pertahankan yang lama)
* Oli Yamalube Sport 10W-40 (4L)
  10 pcs x Rp290,000 = Rp2,900,000
  
Input: "Saya mau ganti olinya jadi oli Castrol, jumlahnya 5 botol. Yamalube tetap ada tapi 3 botol"
Output:
{
  "intent": "modify",
  "modifications": {
      "Oli Yamalube Sport 10W-40 (4L)": 3,
      "Oli Castrol": 5
  }
}

Data Order:
Oke Pak Rolyando, ini detail pesanannya ya: (case mau ganti oli, tapi tetap pertahankan yang lama)
* Oli Yamalube Sport 10W-40 (4L)
  10 pcs x Rp290,000 = Rp2,900,000
Input: "Saya mau nambah oli castrol" (case mau nambah produk, tetap pertahankan yang lama)
Output:
{
  "intent": "modify",
  "modifications": {
      "Oli Yamalube Sport 10W-40 (4L)": 3,
      "Oli Castrol": -1
  }
}

Data Order:
Oke Pak Rolyando, ini detail pesanannya ya: (case mau ganti oli, tapi tetap pertahankan yang lama)
* Oli Yamalube Sport 10W-40 (4L)
  10 pcs x Rp290,000 = Rp2,900,000
Input: "Iya, pesanannya sudah benar." (case konfirmasi)
Output:
{
  "intent": "confirm",
  "modifications": {}
}

Data Order:
Oke Pak Rolyando, ini detail pesanannya ya: (case mau ganti oli, tapi tetap pertahankan yang lama)
* Oli Yamalube Sport 10W-40 (4L)
  10 pcs x Rp290,000 = Rp2,900,000
Input: "tidak" (case konfirmasi)
Output:
{
  "intent": "confirm",
  "modifications": {}
}

Data Order:
Oke Pak Rolyando, ini detail pesanannya ya: (case mau ganti oli, tapi tetap pertahankan yang lama)
* Oli Yamalube Sport 10W-40 (4L)
  10 pcs x Rp290,000 = Rp2,900,000
Input: "Bukan, itu bukan pesanan saya." (case gajadi)
Output:
{
  "intent": "reject",
  "modifications": {}
}

notes, jika user hanya bilang 'tidak' atau sejenisnya, itu berarti dia udah setuju.
notes, jika dari user bilang tidak jadi ke suatu produk, hilangkan produk tersebut di dictionary 'modifications', sisanya pertahankan dan intent nya tetap 'modify'.
notes lagi, jika seandainya user ingin menambahkan suatu produk lain, tambahkan produk yang ingin ditambahkan customer beserta kuantitasnya (qty nya -1 jika customer tidak menyertakan), 
produk sisanya pertahankan di dalam 'modifications'. JANGAN DIHILANGKAN, AWAS.
Jika customer ingin mengganti jumlah kuantitas, ganti kuantitas dari produknya. Produk lain JANGAN DIHILANGKAN ATAU DIRUBAH di dalam json.
Jika customer ingin menambahkan produk, intentnya tetap 'modify' dengan ditambahkan produk yang ingin ditambah customer.
Sekarang, jawab dengan format JSON diatas, JANGAN TAMBAH APAPUN SELAIN SEPERTI FORMAT DIATAS:
Berikut adalah data product yang dipesan customer
'"""+orders+"""'

Berikut adalah user input dari customer
'"""+user_input+"""'
"""
        })
        llm_infer_response = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({
            "role": "assistant",
            "content": llm_infer_response
        })
        return json.loads(llm_infer_response)

    def detect_yes_or_no(self, input_text):
        logger.info('detect yes or no called')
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
        logger.info('detect wrong fields called')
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
        llm_field_list = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({"role": "assistant", "content": llm_field_list})
        try:
            return json.loads(llm_field_list)
        except:
            return []

    def detect_wrong_field(self, user_input):
        logger.info('detect wrong field called')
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
        llm_field = self.model.prompt([self.complete_prompt_task[-1]], temperature=0.1)
        self.complete_prompt_task.append({"role": "assistant", "content": llm_field})
        return llm_field.strip()


