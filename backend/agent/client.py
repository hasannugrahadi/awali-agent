from langchain_core.language_models.chat_models import BaseChatModel

from langchain_groq import ChatGroq
from langchain_openrouter import ChatOpenRouter 

from pydantic import SecretStr

from backend.core.config import settings

def get_llm() -> BaseChatModel:
    groq_llm = ChatGroq(
        api_key=SecretStr(settings.groq_api_key),
        model=settings.groq_model,
        temperature=settings.llm_temperature,
        streaming=True,
        max_tokens=settings.llm_max_tokens,
        reasoning_effort="low",
    )

    openrouter_llm = ChatOpenRouter(
        api_key=SecretStr(settings.openrouter_api_key),
        model=settings.openrouter_model,
        temperature=settings.llm_temperature,
        streaming=True,
        max_tokens=settings.llm_max_tokens,
        max_retries=5
    )

    llm_with_fallback = groq_llm.with_fallbacks([openrouter_llm])
    
    return llm_with_fallback #type: ignore