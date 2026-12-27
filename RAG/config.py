import os
from dotenv import load_dotenv
from openai import OpenAI


load_dotenv()

api_key = os.getenv("AVALAI_API_KEY")
model_name = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")

if not api_key:
    raise RuntimeError(
        "OPENAI_API_KEY is missing. Add it to your .env file."
    )

CLIENT = OpenAI(api_key=api_key, base_url="https://api.avalai.ir/v1")

EMBEDDING_MODEL = "all-MiniLM-L6-v2"
TOP_K = 3

