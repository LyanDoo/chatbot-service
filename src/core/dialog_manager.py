from src.core.ai_assistant import AIAssistant
from src.utils.utility import get_valid_string
from src.core.milvus_search import MilvusSearch
from src.utils.api_client import upsert_user, get_user
from src.utils.states import OpeningState
import sys
import logging
import os
import time

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/dialog_manager.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("dialog_manager")

class ChatContext:
    def __init__(self):
        self.is_greeted = False
        self.state_before = None
        self.cart_items = []
        self.invalid_orders = []
        self.invalid_qty = []
        self.last_recommendations = []
        self.awaiting_product_choice = False
        self.awaiting_checkout = False
        self.order_confirmation_pending = False
        self.ambiguous_product_query = None
        self.clarification_options = []
        self.user_profile = {}
        self.order_summary = None
        self.modified_order = None
        self.last_activity_timestamp = None
        self.timeout_minutes = None

class DialogManager:
    def __init__(self):
        self.state = OpeningState(self)
        self.context = ChatContext()
        self.searcher = MilvusSearch()
        self.channel = None
        model_env = os.getenv("MODEL")
        if not model_env:
            raise ValueError("MODEL not found in environment variables")
        self.ai_assistant = AIAssistant(model_env)
        self.context.last_activity_timestamp = time.time()
        self.context.timeout_minutes = 1

    def set_state(self, state):
        self.state = state

    def handle_input(self, user_input, sender):
        current_time = time.time()
        if current_time - self.context.last_activity_timestamp > self.context.timeout_minutes*60.:
            self.reset_session()
            self.context.last_activity_timestamp = current_time
            return

        self.context.last_activity_timestamp = current_time
        if user_input.lower() == "exit":
            address_name = self.context.user_profile.get('address_name','')
            self.channel.send_message(
                sender,
                f"Terima kasih udah mampir ke Oli Indonesia Jaya ya {address_name}! 🙏\n\n"
                "Kalau butuh bantuan lagi, jangan ragu buat chat Davina ya! Sampai ketemu lagi! 👋✨")
            self.context = ChatContext()
            self.set_state(OpeningState(self))
            return
        else:
            return self.state.handle(user_input, sender)

    def profile_initialization(self, sender):
        profile = self.context.user_profile
        if not profile:
            user_data = get_user(sender)
            if not user_data:
                upsert_user(sender, "phone_number", sender)
            else:
                profile = {
                    "name": get_valid_string(user_data['data'].get("name")),
                    "address_name": get_valid_string(user_data['data'].get("address_name")),
                    "selected_phone_number": get_valid_string(user_data['data'].get("selected_phone_number")),
                    "email": get_valid_string(user_data['data'].get("email")),
                }
                self.context.user_profile = profile

    def reset_session(self):
        logger.info("Resetting session")
        self.set_state(OpeningState(self))

