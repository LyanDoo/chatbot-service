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

def upsert_user(phone_number, field_name, field_value):
    try:
        response = requests.patch(f"{API_URL}/users/{phone_number}", json={
            "field": field_name,
            "value": field_value
        })
        logger.info(f"UPSERT USER Status Code: {response.status_code}")
        logger.info("UPSERT USER Response: {response.text}")
        return response.status_code == 200
    except Exception as e:
        logger.error(f"API error: {e}")
        return False
    
def get_user(phone_number):
    try:
        response = requests.get(f"{API_URL}/users/{phone_number}")
        logger.info(f"GET USER Status Code: {response.status_code}")

        if response.status_code == 200:
            user_data = response.json()
            logger.info(f"GET USER data: {user_data}")
            return user_data
        elif response.status_code == 404:
            logger.info("User does not exist")
        else:
            logger.info(f"Error: {response.text}")
        return None

    except Exception as e:
        logger.error(f"API error: {e}")
        return False
