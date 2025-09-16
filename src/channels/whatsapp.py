import requests
import os
import base64
import queue
import threading
import logging
from dotenv import load_dotenv
from flask import Flask, request, make_response
from src.channels.channel import Channel
from src.core.message_manager import MessageSession
from src.core.schema import ChatModel

load_dotenv(override=True)
user_state = {}

ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
WHATSAPP_BASE_URL = os.getenv("WHATSAPP_BASE_URL", "")
WHATSAPP_API_URL = f"{WHATSAPP_BASE_URL}/{PHONE_NUMBER_ID}/messages"
PUB_DIR_APP_HOST = os.getenv("PUB_DIR_APP_HOST")
VERIFY_TOKEN = os.getenv("VERIFY_TOKEN")  # Set in .env or hardcoded
logger = logging.getLogger('whatsapp')

if ((not ACCESS_TOKEN) or (not PHONE_NUMBER_ID) or (not WHATSAPP_BASE_URL) or (not PUB_DIR_APP_HOST) or (not VERIFY_TOKEN)):
    logger.error("ERROR: Check your env variable")
    raise Exception

class WhatsappChannel(Channel):
    def __init__(self, ai_assistant: ChatModel, host='0.0.0.0', port=5000):
        self.app = Flask(__name__,
                    static_folder=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "public")))
        self.ai_assistant = ai_assistant
        self.user_sessions = {}
        self.sessions = {}
        self.processed_messages = set()
        self.VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "Testing1")
        self.host = host
        self.port = port
        self.message_queue = queue.Queue(5)
        worker = threading.Thread(target=self._process_messages, daemon=True, name="GettingSHitsDone")
        worker.start()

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
                return make_response(challenge, 200)
            else:
                print("Verifikasi token tidak cocok atau mode salah.") # Untuk debugging
                return make_response("Verification token mismatch", 403)

        elif request.method == 'POST':
            data = request.get_json()
            # print(f"Data masuk POST: {data}") # Untuk debugging: Sangat verbose, aktifkan jika perlu

            if not data or "entry" not in data:
                print("Payload POST tidak valid.") # Untuk debugging
                return make_response("Invalid payload", 400)
            
            self.message_queue.put(data)

            return make_response("OK", 200)
        
        else:
            return make_response("Method not allowed", 405)
            
    def _process_messages(self):
        while True:
            try:
                data = self.message_queue.get()
                for entry in data.get("entry", []):
                    for change in entry.get("changes", []):
                        value = change.get("value", {})
                        messages = value.get("messages")

                        if not messages:
                            # Ini mungkin status update, bukan pesan masuk
                            continue
                        for message in messages: # Iterasi setiap pesan dalam array 'messages'
                            message_id = message.get('id')
                            if message_id in self.processed_messages:
                                continue
                            self.processed_messages.add(message_id)

                            # Mendapatkan nomor pengirim
                            sender = message.get("from")

                            # Handle multiple bubble chat, membuat sesi timing baru jika belum ada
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

                            # Pastikan untuk menangani berbagai tipe pesan (text, image, etc.)
                            # Contoh ini fokus pada 'text' messages
                            message_type = message.get("type")

                            if message_type == "text":
                                text_body = message.get("text", {}).get("body", "").strip()
                                if not text_body:
                                    continue # Lewati jika teks kosong
                                print(f"Pesan dari {sender}: {text_body}") # Untuk debugging
                                session.add_message(text_body)

                            elif message_type == "image" and ("image" in message):
                                media_id = message['image'].get("id","")
                                caption = message['image'].get('caption','')
                                headers = {
                                    "Authorization": f"Bearer {ACCESS_TOKEN}"
                                }
                                response_media = requests.get(WHATSAPP_BASE_URL + "/{}/".format(media_id), headers=headers)
                                response_data = response_media.json()
                                media_url = response_data.get('url','')
                                image_data = requests.get(media_url, headers=headers)
                                #encoded_image = base64.b64encode(image_data.content)
                                encoded_image = base64.b64encode(image_data.content).decode("utf-8")  # make a string
                                session.add_img_message(encoded_image)
                                session.add_message(caption)


            except Exception as e:
                print("Error: {}".format(e))
            finally:
                self.message_queue.task_done()

    def _handle_message_session(self, text, sender, **kwargs):
        """
        Fungsi handler yang diteruskan ke MessageSession.
        Ini adalah tempat ai_asisstant invoke akan dipanggil.

        Args:
            sender (str): ID pengirim.
            text (str): Teks pesan dari pengirim.
        """
        # print(f"Memproses pesan dari sesi untuk {sender}: {text}") # Untuk debugging
        if "image" in kwargs:
            self.ai_assistant.handle_input(text, sender, image=kwargs['image'])   
        else: 
            self.ai_assistant.handle_input(text, sender)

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
        except Exception:
            logger.error("❌ Failed to parse WhatsApp API response.")
            response_data = {"error": "Invalid JSON response", "status_code": response.status_code}

        # Always log
        if response.status_code != 200:
            logger.error(f"❌ WhatsApp API Error: {response.status_code} - {response_data}")
        else:
            logger.info(f"✅ WhatsApp Message sent: {response_data}")

        return response_data

    def send_pdf(self, recipient: str, filepath: str, filename: str, message: str):
        headers = {
            "Authorization": f"Bearer {ACCESS_TOKEN}",
            "Content-Type": "application/json"
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": recipient,
            "type": "document",
            "document": {
                "link": f'{PUB_DIR_APP_HOST}{filepath}',
                "filename": filename
            },
            "text": {"body": filename if message == "" else message}
        }
        try:
            response = requests.post(WHATSAPP_API_URL, headers=headers, json=payload)     
            logger.info("Whatsapp PDF sent to {}".format(recipient))
            logger.info("Response JSON: {}".format(response))
            
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 400:
                logger.error(f"400 Bad Request Error: {e}")
                logger.error(f"Response content: {e.response.text}")
            else:
                logger.error(f"Other HTTP Error: {e}")
        except Exception as e:
            logger.error("Error sending PDF: {}".format(e))


