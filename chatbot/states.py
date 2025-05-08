from domain import call_openrouter_with_retry
import json

class State:
    def __init__(self, chatbot, state_data = None):
        self.chatbot = chatbot
        self.state_data = state_data

    def handle(self, user_input):
        raise NotImplementedError()

class OpeningState(State):
    def handle(self, user_input):
        self.chatbot.set_state(IdleState(self.chatbot))
        return "Halo! Saya CS bengkel. Mau tanya rekomendasi, stok, atau beli sesuatu?"

class IdleState(State):
    def handle(self, user_input):
        intent = self.chatbot.nlu.detect_intent(user_input)
        if intent['intent'] == "rekomendasi":
            self.chatbot.set_state(RecommendationState(self.chatbot, intent))
            return self.chatbot.state.handle(user_input)
        elif intent['intent'] == "pembelian":
            # self.chatbot.set_state()
            return "Pembelian"
        elif intent['intent'] == "tanya_stok":
            # self.chatbot.set_state()
            return "Tanya Stok"
        elif intent['intent'] == "lain":
            # self.chatbot.set_state()
            return "lain"
        else:
            return "Maaf, saya belum mengerti maksud anda. Bisa ulangi pertanyaan anda"

class RecommendationState(State):
    def handle(self, user_input):
        if not self.state_data['entity']:
            print('Kalau boleh tahu, barang apa yang mau aku rekomendasikan?')
            self.chatbot.set_state(IdleState(self.chatbot))
        else:
            context = f""
            item = list(self.chatbot.state.state_data['entity'].keys())[0]
            results = self.chatbot.knowledge_base.search_similar_items(item)
            for result in results:
                context += f"Nama barang = {result['nama_barang']}\n"
                context += f"Harga = {result['harga']}\n"
            context_prompt = f"""
                        Berikut adalah informasi yang diperlukan untuk menjawab prompt dari user
                        {context}
                        jawab sesuai konteks tanpa ada informasi tambahan.
                        Kemudian tanyakan mana produk yang mau dipilih oleh customer.
                        Berikut promptnya:
                        "{item}"
                        """
            self.chatbot.nlu.complete_prompt_cs.append({
                'role': 'user',
                'content': context_prompt,
            })
            llm_response = call_openrouter_with_retry(
                model="meta-llama/llama-4-scout:free",
                messages=self.chatbot.nlu.complete_prompt_cs,
            )
            self.chatbot.nlu.complete_prompt_cs.append({
                'role': 'assistant',
                'content': llm_response,
            })
            # print('LLM RESPONSE: ', llm_response)
            self.chatbot.set_state(OrderState(self.chatbot, self.chatbot.state.state_data))
            return llm_response

class OrderState(State):
    def handle(self, user_input, state_data = None):
        context_prompt = """
Berdasarkan input prompt customer, tolong berikan dalam bentuk dictionary python :
{
"Nama barang 1": kuantitas(dalam int),
"Nama barang 2": kuantitas(dalam int),
....
}
Jika input prompt dari customer tidak jelas atau jauh dari pembahasan, cukup berikan dictionary kosong.
jangan tambah informasi lain 
berikut promptnya
'""" + user_input + """'"""
        self.chatbot.nlu.complete_prompt_task.append({
            'role': 'user',
            'content': context_prompt,
        })
        llm_response = call_openrouter_with_retry(
            model="meta-llama/llama-4-scout:free",
            messages=self.chatbot.nlu.complete_prompt_task
        )
        self.chatbot.nlu.complete_prompt_task.append({
            'role': 'assistant',
            'content': llm_response,
        })
        llm_response = json.loads(llm_response)
        # print("LLM RESPONSE", llm_response)
        print("INFO: after query user order")
        if not llm_response:
            return "Maaf saya tidak mengerti, boleh tolong ketikan lagi mau pilih produk yang mana"

        context_prompt_req_personal_data = f"""
Tugasmu selanjutnya adalah meminta informasi personal untuk keperluan pembuatan invoice.
Tolong mintakan:
Nama lengkap, email, dan nomor telepon

ini input prompt yang diberikan user, tapi kamu tidak perlu menjawab itu, kamu hanya perlu memintakan data yang saya suruh diatas ini
'{user_input}'
"""
        self.chatbot.nlu.complete_prompt_cs.append({
            'role': 'user',
            'content': context_prompt_req_personal_data,
        })
        llm_response_req_personal_data = call_openrouter_with_retry(
            model="meta-llama/llama-4-scout:free",
            messages=self.chatbot.nlu.complete_prompt_cs,
        )
        self.chatbot.nlu.complete_prompt_cs.append({
            'role': 'assistant',
            'content': llm_response_req_personal_data,
        })
        print(llm_response_req_personal_data)
        print("INFO: after questioning req personal data")

        user_input_personal_data = input("Anda: \n")
        context_prompt_query_personal_data = f"""
Tugasmu adalah mengambil data berupa
Nama lengkap, email, dan nomor telepon
yang diberikan oleh customer melalui input prompt.
Berikan hasilnya dalam bentuk json dengan key "nama_lengkap", "email", dan "nomor telepon".
buat dalam satu baris, jangan menaruh karakter yang tidak perlu seperti spasi.
Jangan tambah informasi lain apapun.
berikut input promptnya
'{user_input_personal_data}'
        """
        self.chatbot.nlu.complete_prompt_task.append({
            'role': 'user',
            'content': context_prompt_query_personal_data,
        })
        llm_response_query_personal_data = call_openrouter_with_retry(
            model="meta-llama/llama-4-scout:free",
            messages=self.chatbot.nlu.complete_prompt_task,
        )
        self.chatbot.nlu.complete_prompt_task.append({
            'role': 'assistant',
            'content': llm_response_query_personal_data,
        })

        context_prompt_preconfirm = f"""
Baik sekarang tugasmu adalah konfirmasi kembali apa yang ingin dipesan customer.
Tolong list semua produk yang ingin dia pesan, kemudian berikan juga total harganya.
Kemudian tolong konfirmasi juga nama lengkapnya, email, dan nomor teleponnya sesuai dengan input prompt yang akan diberikan dibawah.
Kemudian Tanyakan apakah pesanannya sudah sesuai dan ingin segera dibuatkan invoice.
Jangan menambah informasi tambahan lainnya
berikut promptnya.
{user_input_personal_data}
        """
        self.chatbot.nlu.complete_prompt_cs.append({
            'role': 'user',
            'content': context_prompt_preconfirm,
        })
        llm_response_preconfirm = call_openrouter_with_retry(
            model="meta-llama/llama-4-scout:free",
            messages=self.chatbot.nlu.complete_prompt_cs
        )
        self.chatbot.nlu.complete_prompt_cs.append({
            'role': 'assistant',
            'content': llm_response_preconfirm,
        })
        print("INFO: after llm answer preconfirm")
        # print("LLM RESPONSE PRECONFIRM", llm_response_preconfirm)
        self.chatbot.set_state(ConfirmationOrderState(self.chatbot, llm_response))
        return llm_response_preconfirm

class ConfirmationOrderState(State):
    def handle(self, user_input, state_data = None):
        # if not self.state_data:
        #     self.chatbot.set_state(OrderState(self.chatbot))
        #     return
        # else:
        print("good")