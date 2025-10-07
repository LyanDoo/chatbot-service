from src.core.ai_assistant import CustomerServiceWorkflow, ConversationState
from src.core.config import Config, setup_logging
from src.core.db import VectorDatabase
from src.core.schema import CustomerProfile, TenantProfile
from src.channels.whatsapp import WhatsappChannel
from src.channels.windows_tui import WindowsTUIChannel
from src.data.init_data import init_dummy_data
from dotenv import load_dotenv
import sys
import os

setup_logging()
load_dotenv()

COMPANY_NAME = os.getenv('COMPANY_NAME', 'Bengkel Astro')
CS_BOT_NAME = os.getenv('CS_BOT_NAME','Michelle')


def run_chatbot():
    """Run The Chatbot Flow"""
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
        "context": {"last_search_results": []},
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

    chatbot = CustomerServiceWorkflow(config, vector_db, initial_state, initial_tenant_data)

    while True:
        try:
            user_input = input("User: ")
            if user_input.lower() in ["quit", "exit", "q"]:
                print("Goodbye!")
                break
            response = chatbot.chat(user_input, user_id="default_user")
            print(f"Bot: {response}")
        except Exception as e:
            print(f"An error occurred: {e}")
            break

def run_server():
    """Run The Chatbot Flow"""
    config = Config()
    vector_db = VectorDatabase(config)
    cart = []
    customer_data : CustomerProfile = {
        "name": None,
        "email": None,
        "phone": None,
        "honorifics": None,
        "id": None,
        "selected_phone_number": None
    } 
    initial_state : ConversationState = {
        "messages": [],
        "user_intent": None,
        "context": {"last_search_results": []},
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
    chatbot = CustomerServiceWorkflow(config, vector_db, initial_state, initial_tenant_data)
    whatsapp_channel = WhatsappChannel(chatbot)
    chatbot.channel = whatsapp_channel

    whatsapp_channel.run()

def run_windows_tui():
    """Run The Chatbot Flow"""
    config = Config()
    vector_db = VectorDatabase(config)
    cart = []
    customer_data : CustomerProfile = {
        "name": None,
        "email": None,
        "phone": None,
        "honorifics": None,
        "id": None,
        "selected_phone_number": None
    } 
    initial_state : ConversationState = {
        "messages": [],
        "user_intent": None,
        "context": {"last_search_results": []},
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
    chatbot = CustomerServiceWorkflow(config, vector_db, initial_state, initial_tenant_data)
    tui_channel = WindowsTUIChannel(chatbot)

    chatbot.channel = tui_channel

    tui_channel.run()

if __name__ == "__main__":
    if len(sys.argv) > 1:
        if sys.argv[1] == "init":
            print("Initializing dummy data")
            init_dummy_data()
        elif sys.argv[1] == "run":
            if len(sys.argv) <= 2:
                run_server()
            else:
                if sys.argv[2] == "whatsapp":
                    run_server()
                elif sys.argv[2] == "tui":
                    run_windows_tui()
                else:
                    print("Error: Channel {} not available".format(sys.argv[2]))
                    raise
        else:
            print("Unknown command {}".format(sys.argv[1]))
    else:
        run_server()