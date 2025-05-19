import requests
from dotenv import load_dotenv
import os

API_URL = os.getenv("API_URL")

def upsert_user(phone_number, field_name, field_value):
    try:
        response = requests.patch(f"{API_URL}/users/{phone_number}", json={
            "field": field_name,
            "value": field_value
        })
        print("Status Code:", response.status_code)
        print("Response:", response.text)
        return response.status_code == 200
    except Exception as e:
        print("API error:", e)
        return False
    
def get_user(phone_number):
    try:
        response = requests.get(f"{API_URL}/users/{phone_number}")
        print("Status Code:", response.status_code)

        if response.status_code == 200:
            user_data = response.json()
            print("User Data:", user_data)
            return user_data
        elif response.status_code == 404:
            print(f"User with the ID of {phone_number} is not found")
        else:
            print("Error:", response.text)
        return None

    except Exception as e:
        print("API error:", e)
        return False
