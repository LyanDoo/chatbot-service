import requests
from dotenv import load_dotenv
import os

load_dotenv()
AUTH = os.getenv('OPENROUTER_API_KEY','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')
print('AUTH: ', AUTH)
url = "https://openrouter.ai/api/v1/credits"

headers = {"Authorization": "Bearer {}".format(AUTH)}

response = requests.get(url, headers=headers)

print(response.json())