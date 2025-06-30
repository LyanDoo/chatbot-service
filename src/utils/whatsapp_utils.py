import requests
import os
import sys
import logging
from dotenv import load_dotenv
from flask import Flask, request
from pathlib import Path

from src.core.dialog_manager import DialogManager
from src.utils.message_manager import ChatHistoryManager
from src.utils.channel import Channel
from src.utils.message_manager import MessageSession

load_dotenv(override=True)
user_state = {}

ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
WHATSAPP_API_URL = f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages"
APP_HOST = os.getenv("APP_HOST")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "Testing1")  # Set in .env or hardcoded
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/whatsapp.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


class WhatsappChannel(Channel):
    def __init__(self, host='0.0.0.0', port=5000):
        self.app = Flask(__name__,
                    static_folder=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "public")))
        self.user_sessions = {}
        self.VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "Testing1")
        self.sessions = {}
        self.host = host
        self.port = port
        self.chat_history_manager = ChatHistoryManager()

        # Mendaftarkan rute webhook
        self._register_routes()

    def _register_routes(self):
        """
        Mendaftarkan rute-rute Flask untuk webhook.
        Menggunakan metode instance untuk menangani permintaan.
        """
        @self.app.route('/webhook', methods=['GET', 'POST'])
        def webhook_handler():
            # Menggunakan self untuk mengakses metode atau atribut kelas
            return self._handle_webhook()

    def _handle_webhook(self):
        """
        Menangani permintaan webhook dari Meta (verifikasi GET dan pesan POST).
        """
        if request.method == 'GET':
            # Tantangan verifikasi dari Meta
            mode = request.args.get("hub.mode")
            token = request.args.get("hub.verify_token")
            challenge = request.args.get("hub.challenge")

            if mode == "subscribe" and token == self.VERIFY_TOKEN:
                print("Webhook terverifikasi dengan sukses!") # Untuk debugging
                return challenge, 200
            else:
                print("Verifikasi token tidak cocok atau mode salah.") # Untuk debugging
                return "Verification token mismatch", 403

        if request.method == 'POST':
            data = request.get_json()
            # print(f"Data masuk POST: {data}") # Untuk debugging: Sangat verbose, aktifkan jika perlu

            if not data or "entry" not in data:
                print("Payload POST tidak valid.") # Untuk debugging
                return "Invalid payload", 400

            for entry in data.get("entry", []):
                for change in entry.get("changes", []):
                    value = change.get("value", {})
                    messages = value.get("messages")

                    if not messages:
                        # Ini mungkin status update, bukan pesan masuk
                        continue
                    for message in messages: # Iterasi setiap pesan dalam array 'messages'
                        sender = message.get("from")
                        # Pastikan untuk menangani berbagai tipe pesan (text, image, etc.)
                        # Contoh ini fokus pada 'text' messages
                        message_type = message.get("type")

                        if message_type == "text":
                            text_body = message.get("text", {}).get("body", "").strip()
                            if not text_body:
                                continue # Lewati jika teks kosong
                            print(f"Pesan dari {sender}: {text_body}") # Untuk debugging

                            # Dapatkan sesi atau buat yang baru
                            if sender not in self.user_sessions:
                                self.user_sessions[sender] = DialogManager()
                                self.user_sessions[sender].channel = self
                            session = self.sessions.get(sender)
                            if not session:
                                print(f"Membuat sesi timing baru untuk pengirim: {sender}") # Untuk debugging
                                session = MessageSession(
                                    sender=sender,
                                    # Mengikat _handle_message_session sebagai handler_func
                                    handler_func=self._handle_message_session,
                                    cleanup_func=self._cleanup_session,
                                )
                                self.sessions[sender] = session

                            # Tambahkan pesan ke sesi.
                            # Logika sebenarnya dari pemrosesan pesan (dialog_manager.handle_input)
                            # akan dipanggil oleh MessageSession saat ada pesan baru.
                            session.add_message(text_body)

                        # Anda bisa menambahkan penanganan untuk tipe pesan lain di sini
                        # elif message_type == "image":
                        #     # Handle gambar
                        #     pass
                        # elif message_type == "button":
                        #     # Handle klik tombol
                        #     pass
                        # else:
                        #     print(f"Tipe pesan tidak didukung: {message_type}")


            return "OK", 200

    def _cleanup_session(self, sender):
        """
        Membersihkan sesi untuk pengirim tertentu.
        Ini adalah metode pembantu internal.

        Args:
            sender (str): ID pengirim yang sesinya akan dibersihkan.
        """
        if sender in self.sessions:
            print(f"Membersihkan sesi untuk pengirim: {sender}") # Untuk debugging
            del self.sessions[sender]

    def _handle_message_session(self, text, sender):
        """
        Fungsi handler yang diteruskan ke MessageSession.
        Ini adalah tempat DialogManager akan dipanggil.

        Args:
            sender (str): ID pengirim.
            text (str): Teks pesan dari pengirim.
        """
        print(f"Memproses pesan dari sesi untuk {sender}: {text}") # Untuk debugging
        self.user_sessions[sender].handle_input(text, sender)

    def run(self):
        """
        Menjalankan Flask application.
        """
        print(f"Menjalankan WhatsApp Bot di http://{self.host}:{self.port}")
        self.app.run(host=self.host, port=self.port) # debug=True untuk pengembangan

    def send_message(self, recipient: str, message: str) -> dict:
        headers = {
            "Authorization": f"Bearer {ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "text",
            "text": {"body": message}
        }
        response = requests.post(WHATSAPP_API_URL, headers=headers, json=payload)
        try:
            response_data = response.json()
            # print(response_data)
        except Exception:
            logger.error("❌ Failed to parse WhatsApp API response.")
            response_data = {"error": "Invalid JSON response", "status_code": response.status_code}

        # Always log
        if response.status_code != 200:
            logger.error(f"❌ WhatsApp API Error: {response.status_code} - {response_data}")
        else:
            # logger.info(f"✅ WhatsApp Message sent: {response_data}")
            self.chat_history_manager.add_message(recipient, 'assistant', message)

        return response_data

    def send_pdf(self, recipient: str, filepath: str, filename: str, message: str) -> dict:
        headers = {
            "Authorization": f"Bearer {ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "document",
            "document": {
                "link": f'{APP_HOST}/public/{filepath}',
                "filename": filename
            },
            "text": {"body": message}
        }
        response = requests.post(WHATSAPP_API_URL, headers=headers, json=payload)
        return response.json()
