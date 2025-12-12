import os

# API Configuration
from dotenv import load_dotenv
load_dotenv()

# API Configuration
API_KEY = os.environ.get("OPENAI_API_KEY")
MODEL_NAME = "gpt-5-mini"  # STRICTLY ENFORCED

# Database Configuration
DB_DIR = "data/chroma_db"
EMBEDDING_MODEL = "text-embedding-3-large"
