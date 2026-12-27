import os
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

api_key = os.getenv("AVALAI_API_KEY")
if not api_key:
    raise RuntimeError(
        "OPENAI_API_KEY is missing. Add it to your .env file."
    )

MODEL_NAMES = [
    name
    for name in (
        os.getenv("MODEL_1"),
        os.getenv("MODEL_2"),
        os.getenv("MODEL_3"),
    )
    if name   
]

if not MODEL_NAMES:
    raise RuntimeError("No model is set. Define MODEL_1, MODEL_2 or MODEL_3 in .env.")

CLIENT = OpenAI(api_key=api_key, base_url="https://api.avalai.ir/v1")
