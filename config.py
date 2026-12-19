import os
from dotenv import load_dotenv
from smolagents import OpenAIServerModel

load_dotenv()

SERP_API_KEY = os.getenv("SERP_API_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_API_BASE = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
MODEL_ID = os.getenv("MODEL_ID", "gpt-4o-mini")


def get_model() -> OpenAIServerModel:
    return OpenAIServerModel(
        model_id=MODEL_ID,
        api_base=OPENAI_API_BASE,
        api_key=OPENAI_API_KEY,
    )
