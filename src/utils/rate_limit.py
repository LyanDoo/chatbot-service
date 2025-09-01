import requests
import json
from dotenv import load_dotenv
import os

load_dotenv()
AUTH = os.getenv('OPENROUTER_API_KEY','')

"""
The result:
type Key = {
  data: {
    label: string;
    usage: number; // Number of credits used
    limit: number | null; // Credit limit for the key, or null if unlimited
    is_free_tier: boolean; // Whether the user has paid for credits before
  };
};
"""
response = requests.get(
  url="https://openrouter.ai/api/v1/key",
  headers={
    "Authorization": "Bearer {}".format(AUTH)
  }
)

print(json.dumps(response.json(), indent=2))

