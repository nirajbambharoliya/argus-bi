import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


def search_web(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.tavily_api_key:
        return []

    try:
        resp = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": settings.tavily_api_key,
                "query": query,
                "max_results": max_results,
                "include_answer": False,
            },
            timeout=30,
        )
        resp.raise_for_status()
        results = resp.json().get("results", [])
        return [
            {
                "source": "tavily",
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "snippet": item.get("content", "")[:500],
            }
            for item in results
        ]
    except Exception:
        logger.exception("tavily search failed")
        return []
