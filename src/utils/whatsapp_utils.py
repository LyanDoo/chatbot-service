import requests
import os
import sys
from dotenv import load_dotenv
from src.utils.message_manager import ChatHistoryManager

load_dotenv(override=True)
user_state = {}

ACCESS_TOKEN = os.getenv("ACCESS_TOKEN")
PHONE_NUMBER_ID = os.getenv("PHONE_NUMBER_ID")
WHATSAPP_API_URL = f"https://graph.facebook.com/v19.0/{PHONE_NUMBER_ID}/messages"
APP_HOST = os.getenv("APP_HOST")

import logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/whatsapp.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


def send_whatsapp_message(recipient: str, message: str) -> dict:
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
    chatbot_history_manager = ChatHistoryManager()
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
        chatbot_history_manager.add_message(recipient, 'assistant', message)

    return response_data

def send_whatsapp_pdf(recipient: str, filepath: str, filename: str, message: str) -> dict:
    headers = {
        "Authorization": f"Bearer {ACCESS_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient,
        "type": "document",
        "document": {
            "link": f'{APP_HOST}/{filepath}',
            "filename": filename
        },
        "text": {"body": message}
    }
    response = requests.post(WHATSAPP_API_URL, headers=headers, json=payload)
    return response.json()