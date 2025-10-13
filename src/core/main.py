from src.core.ai_assistant import CustomerServiceWorkflow, ConversationState
from src.core.config import Config, setup_logging
from src.core.db import VectorDatabase
from src.core.schema import CustomerProfile, TenantProfile
from src.channels.whatsapp import WhatsappChannel
from src.channels.windows_tui import WindowsTUIChannel
from src.channels.linux_tui import LinuxTUIChannel
from src.data.init_data import init_dummy_data
from dotenv import load_dotenv
from typing import Tuple
import sys
import os
import logging

setup_logging()
load_dotenv()

logger = logging.getLogger('main')

COMPANY_NAME = os.getenv('COMPANY_NAME', 'Bengkel Astro')
CS_BOT_NAME = os.getenv('CS_BOT_NAME','Michelle')

def initialize() -> Tuple[Config, VectorDatabase, ConversationState, TenantProfile]:
    logger.info("Initializing State")
    config = Config()
    vector_db = VectorDatabase(config)
    cart = []
    customer_data : CustomerProfile = {
        "name": None,
        "honorifics": None,
        "email": None,
        "phone": None,
        "id" : None,
        "selected_phone_number": None
    } 
    initial_state : ConversationState = {
        "messages": [],
        "user_intent": None,
        "cart_items": cart,
        "user_id": "",
        "current_step": "start",
        "last_route_message": None,
        "customer_profile": customer_data
    }
    initial_tenant_data : TenantProfile = {
        'address': None,
        'id' : 1,
        'name' : COMPANY_NAME,
        'cs_name': CS_BOT_NAME,
        'phone_number': None
    }
    return (config, vector_db, initial_state, initial_tenant_data)

def run_whatsapp_server():
    """Run The Chatbot Flow"""
    logger.info("Running Whatsapp Server")
    config, vector_db, initial_state, initial_tenant_data = initialize()
    chatbot = CustomerServiceWorkflow(config, vector_db, initial_state, initial_tenant_data)
    whatsapp_channel = WhatsappChannel(chatbot)
    chatbot.channel = whatsapp_channel
    whatsapp_channel.run()

def run_windows_tui():
    logger.info("Running Windows TUI")
    config, vector_db, initial_state, initial_tenant_data = initialize()
    chatbot = CustomerServiceWorkflow(config, vector_db, initial_state, initial_tenant_data)
    tui_channel = WindowsTUIChannel(chatbot)
    chatbot.channel = tui_channel
    tui_channel.run()

def run_linux_tui():
    logger.info("Running Linux TUI")
    config, vector_db, initial_state, initial_tenant_data = initialize()
    chatbot = CustomerServiceWorkflow(config, vector_db, initial_state, initial_tenant_data)
    tui_channel = LinuxTUIChannel(chatbot=chatbot)
    chatbot.channel = tui_channel
    tui_channel.run()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "init":
            logger.info("Initializing dummy data")
            print("Initializing dummy data")
            init_dummy_data()
        elif sys.argv[1] == "run":
            if len(sys.argv) <= 2:
                run_whatsapp_server()
            else:
                if sys.argv[2] == "whatsapp":
                    run_whatsapp_server()
                elif sys.argv[2] == "tui":
                    os_name = os.name
                    if os_name == "posix":
                        run_linux_tui()
                    elif os_name == "nt":
                        run_windows_tui()
                else:
                    print("Error: Channel {} not available".format(sys.argv[2]))
                    raise
        else:
            print("Unknown command {}".format(sys.argv[1]))
    else:
        run_whatsapp_server()