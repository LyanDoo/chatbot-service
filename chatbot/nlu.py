import json
from domain import call_openrouter_with_retry

class NLU:
    def __init__(self):
        self.complete_prompt_task = [
            {
                'role': 'system',
                'content': """
                        Kamu adalah Customer Service pada Perusahaan Bengkel Motor "Sista Motors".
                        Sista Motors menjual berbagai macam oli motor.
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
                        Kamu adalah Customer Service pada Perusahaan Bengkel Motor "Sista Motors".
                        Kamu akan menjawab dengan menggunakan bahasa yang santai dan chill ala anak jaksel tapi tetap sopan.
                        Kalo kamu customer mengenalkan namanya, panggil kak beserta namanya. Misalnya Kak Nia (contoh saja)
                        Produk kamu adalah oli motor dengan berbagai macam merek oli. 
                        Kamu hanya menjawab berdasarkan pengetahuan/konteks akan oli motor yang akan diberikan bersamaan dengan prompt user.
                        Sebelum menjawab prompt customer, kamu WAJIB membaca konteks yang diberikan.
                        Setiap input prompt dimasukan di dalam tanda petik dua.
                        Jangan memberikan informasi tambahan kecuali diperintahkan di dalam konteks
                        """
            }
        ]
    def detect_intent(self, user_input):
        user_input = user_input.lower()
        classify_prompt = f"""
                Tugasmu adalah mengklasifikasi apa yang kira-kira diinginkan user, apakah itu adalah rekomendasi, tanya_stok, pembelian, lain.
                Kemudian, berdasarkan input dari user, coba tentukan objek apa yang sedang fokus ditanyakan/dibahas oleh user (ini opsional. Jika tidak ada, kosongkan saja, jangan MEMNDUGA-DUGA)
                Kamu hanya perlu menjawab dalam format json dengan key 'intent' berisiikan keinginan user dan 'entity' yang berisikan json object lagi.
                json object tersebut berisikan key string dengan nama objek yang sedang fokus dibahas dan berisi berapa kuantitasnya, 
                misal "oli honda" : 3 yang berarti obyeknya oli honda dengan kuantitas 3 (python dictionary ini bersifat opsional, bisa ada atau tidak bergantung prompt user. default 1 Jika tidak ada kuantitas)
                Jangan berikan penjelasan tambahan
                tolong hal-hal yang tidak perlu dihilangkan saja seperti spasi yang tidak perlu, tanda petik yang tidak perlu , dan lain-lain.
                Buat json nya dalam 1 baris!!
                
                berikut adalah promptnya
                "{user_input}"
                """
        self.complete_prompt_task.append({
            'role': 'user',
            'content': classify_prompt,
        })
        llm_response = call_openrouter_with_retry(
            model="meta-llama/llama-4-scout:free",
            messages=self.complete_prompt_task,
        )
        self.complete_prompt_task.append({
            'role': 'assistant',
            'content': llm_response,
        })
        print(llm_response)
        return json.loads(llm_response)

# Testing
if __name__ == "__main__":
    nlu = NLU()
    print("Masukan prompt")
    user_input = input()
    res = nlu.detect_intent(user_input)
    print(res)
