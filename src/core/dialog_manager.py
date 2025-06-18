from src.core.ai_assistant import AIAssistant
from src.utils.order_utility import Order
from src.utils.utility import get_valid_string
from src.core.milvus_search import MilvusSearch
from src.utils.api_client import upsert_user, get_user
from src.utils.states import OpeningState
import sys
import logging
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/dialog_manager.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("dialog_manager")
searcher = MilvusSearch()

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

class DialogManager:
    def __init__(self, send_message_function, send_pdf_function):
        self.state = OpeningState(self)
        self.context = ChatContext()
        self.searcher = searcher
        self.order_utility = Order()
        self.send_response = send_message_function
        self.send_pdf = send_pdf_function
        model_env = os.getenv("MODEL")
        if not model_env:
            raise ValueError("MODEL not found in environment variables")
        self.ai_assistant = AIAssistant(model_env)

    def set_state(self, state):
        self.state = state

    def handle_input(self, user_input, sender):
        if user_input.lower() == "exit":
            address_name = self.context.user_profile.get('address_name','')
            self.send_response(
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
                upsert_user(
                    sender,
                    {
                        "selected_phone_number": sender,
                    }
                )
            else:
                profile = {
                    "name": get_valid_string(user_data['data'].get("name")),
                    "address_name": get_valid_string(user_data['data'].get("address_name")),
                    "selected_phone_number": get_valid_string(user_data['data'].get("selected_phone_number")),
                    "email": get_valid_string(user_data['data'].get("email")),
                }
        self.context.user_profile = profile

