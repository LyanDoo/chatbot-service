import requests
import os
import sys
import logging

API_URL = os.getenv("API_URL")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("logs/api_backend.log"), logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("dialog_manager")

def upsert_user(phone_number, name="", address_name="", selected_phone_number="", email="", shops_id=1, token_input=10, token_output=10,cost=5000):
    try:
        response = requests.patch(f"{API_URL}/users/{phone_number}", json={
            "phone_number": phone_number ,
            "name": name,
            "address_name": address_name,
            "selected_phone_number": selected_phone_number,
            "email": email,
            "shops_id": shops_id,
            "token_input": token_input,
            "token_output": token_output,
            "cost": cost,
        })
        logger.info(f"Status Code: {response.status_code}")
        logger.info(f"Response: {response.text}")
        return response.status_code == 200
    except Exception as e:
        logger.error(f"API error: {e}")
        return False
    
def get_user(phone_number):
    try:
        response = requests.get(f"{API_URL}/users/{phone_number}")
        logger.info(f"Status Code: {response.status_code}")

        if response.status_code == 200:
            user_data = response.json()
            logger.info(f"User data: {user_data}")
            return user_data
        elif response.status_code == 404:
            logger.info("User does not exist")
        else:
            logger.info(f"Error: {response.text}")
        return None

    except Exception as e:
        logger.error(f"API error: {e}")
        return False
