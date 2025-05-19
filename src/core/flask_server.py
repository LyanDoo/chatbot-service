import sys
import os
from flask import Flask, request, send_from_directory
from src.utils.message_manager import MessageSession

# Tambahkan path ke direktori root project CHATBOT_AI
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from src.core.dialog_manager import handle_user_input

app = Flask(__name__, static_folder=os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "public")))

VERIFY_TOKEN = os.getenv("VERIFY_TOKEN", "Testing1")  # Set in .env or hardcoded
sessions = {}

def cleanup_session(sender):
    if sender in sessions:
        del sessions[sender]

@app.route('/webhook', methods=['GET', 'POST'])
def webhook():
    if request.method == 'GET':
        # Verification challenge from Meta
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")

        if mode == "subscribe" and token == VERIFY_TOKEN:
            return challenge, 200
        else:
            return "Verification token mismatch", 403

    if request.method == 'POST':
        data = request.get_json()
        if not data or "entry" not in data:
            return "Invalid", 400

        for entry in data["entry"]:
            for change in entry["changes"]:
                value = change["value"]
                messages = value.get("messages")
                if not messages:
                    continue
                    
                message = messages[0]
                sender = message["from"]
                text = message.get("text", {}).get("body", "").strip()

                session = sessions.get(sender)
                if not session:
                    session = MessageSession(
                        sender=sender,
                        handler_func=handle_user_input,
                        cleanup_func=cleanup_session
                    )
                    sessions[sender] = session

                session.add_message(text)

                # skip_prompt = handle_user_input(sender, text)
                # while skip_prompt:
                #     skip_prompt = handle_user_input(sender, text)

        return "OK", 200

if __name__ == "__main__":
    app.run(port=5000)
