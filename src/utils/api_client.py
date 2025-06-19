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
logger = logging.getLogger("api_backend")

def upsert_user(phone_number, user_data):
    try:
        response = requests.patch(f"{API_URL}/users/{phone_number}", json=user_data)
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

def create_user_transaction(sender, shops_id, token_input, token_output, pdf_paths="/invoices"):
    try:
        user_data = get_user(sender)
        data = {
            'user_id': user_data['data']['id'],
            'shops_id': shops_id,
            'token_input': token_input,
            'token_output': token_output
        }
        if not pdf_paths:
            pdf_paths = ["NULL"]
        for path in pdf_paths:
            data['pdf_path'] = path
            response = requests.post(f"{API_URL}/transactions", json=data)
            if response.status_code == 200 or response.status_code == 201:
                user_data = response.json()
                logger.info(f"User data: {user_data}")
                return user_data
            elif response.status_code == 404:
                logger.info("User does not exist")
            else:
                logger.error(f"Error: {response.text}")
        return None

    except Exception as e:
        logger.error(f"API error: {e}")

if __name__ == "__main__":
    API_URL = "http://localhost:8080/v1"
    print(create_user_transaction("628979515232", 1, 10,20))
