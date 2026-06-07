from typing import List, Optional

from app.config import get_settings


def embed_text(text: str) -> Optional[List[float]]:
    settings = get_settings()
    if not settings.openai_api_key or not text.strip():
        return None

    from langchain_openai import OpenAIEmbeddings

    client = OpenAIEmbeddings(
        model=settings.openai_embedding_model,
        api_key=settings.openai_api_key,
    )
    return client.embed_query(text)


def run_prompt(system: str, user: str) -> Optional[str]:
    settings = get_settings()
    if not settings.openai_api_key:
        return None

    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        model=settings.openai_model,
        api_key=settings.openai_api_key,
        temperature=0.2,
    )
    response = llm.invoke(
        [SystemMessage(content=system), HumanMessage(content=user)]
    )
    return response.content
