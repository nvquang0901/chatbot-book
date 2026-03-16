
from openai import OpenAI
import os
from dotenv import load_dotenv

load_dotenv()

try:
    client = OpenAI()
    print("Has conversations:", hasattr(client, 'conversations'))
    print("Has responses:", hasattr(client, 'responses'))
    print("Dir client:", dir(client))
except Exception as e:
    print(e)
