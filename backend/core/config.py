import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def get_required_env(key: str) -> str:
    value = os.getenv(key)

    if value is None or value.strip() == "":
        raise RuntimeError(f"Environment variable {key} belum diisi di .env")

    return value


@dataclass(frozen=True)
class Settings:
    groq_api_key: str
    groq_model: str
    
    openrouter_api_key: str
    openrouter_model: str
    
    llm_temperature: float
    llm_max_tokens: int

    database_url: str
    
    embedding_model_path: str
    
    retrieval_top_k: int
    retrieval_chunk_max_chars: int
    
    admin_username: str
    admin_password: str


settings = Settings(
    groq_api_key=get_required_env("GROQ_API_KEY"),
    groq_model=get_required_env("GROQ_MODEL"),
    
    openrouter_api_key= get_required_env("OPENROUTER_API_KEY"),
    openrouter_model=get_required_env("OPENROUTER_MODEL"),
    
    llm_temperature=float(get_required_env("LLM_TEMPERATURE")),
    llm_max_tokens=int(get_required_env("LLM_MAX_TOKENS")),
    
    database_url=get_required_env("DATABASE_URL"),
    
    embedding_model_path=get_required_env("EMBEDDING_MODEL_PATH"),
    
    retrieval_top_k=int(get_required_env("RETRIEVAL_TOP_K")),
    retrieval_chunk_max_chars=int(get_required_env("RETRIEVAL_CHUNK_MAX_CHARS")),

    admin_username=os.getenv("ADMIN_USERNAME", "admin@example.com"),
    admin_password=os.getenv("ADMIN_PASSWORD", "admin123"),
)