import requests
import os
import logging
from dotenv import load_dotenv
from src.core.schema import CustomerProfile
from typing import Optional

logger = logging.getLogger("api_backend")

load_dotenv()
API_URL = os.getenv("API_URL")

def upsert_user(phone_number, user_data):
    try:
        response = requests.patch(f"{API_URL}/users/{phone_number}", json=user_data)
        logger.info(f"Status Code: {response.status_code}")
        logger.info(f"Response: {response.text}")
        return response.status_code == 200
    except Exception as e:
        logger.error(f"API error: {e}")
        return False
    
def get_user(phone_number) -> Optional[CustomerProfile]:
    try:
        response = requests.get(f"{API_URL}/users/{phone_number}")
        logger.info(f"Status Code: {response.status_code}")

        if response.status_code == 200:
            user_data = response.json()
            result = CustomerProfile(
                id=user_data['data']['id'],
                name=user_data['data']['name'],
                honorifics=user_data['data']['address_name'],
                email=user_data['data']['email'],
                phone=user_data['data']['phone_number'],
                selected_phone_number=user_data['data']['selected_phone_number']
            )
            logger.info(f"User data: {user_data}")
            return result
        elif response.status_code == 404:
            logger.info("User does not exist")
        else:
            logger.info(f"Error: {response.text}")
        return None

    except Exception as e:
        logger.error(f"API error: {e}")
        return None

def create_user_transaction(sender, shops_id, token_input, token_output, pdf_paths="/invoices") -> Optional[CustomerProfile]:
    try:
        user_data = get_user(sender)
        if not user_data:
            logger.error(f'User {sender} not found in backend')
            raise
        data = {
            'user_id': user_data['id'],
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
        return None

def test_function():
    try:
        phone_number = '000000000'
        data = get_user(phone_number)
        print(data)
        upsert_user(phone_number, {
            "name": "test name"
        })
        create_user_transaction(phone_number, 1, 123, 123)
    except Exception as e:
        logger.error("Error: {}".format(e) )

if __name__ == "__main__":
    # print(create_user_transaction("628979515232", 1, 10,20))
    test_function()