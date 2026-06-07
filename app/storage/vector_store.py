import logging
import uuid
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agents.llm import embed_text
from app.storage.models import Document

logger = logging.getLogger(__name__)


def _source_text(source: dict[str, Any]) -> str:
    parts = [
        source.get("title") or "",
        source.get("snippet") or "",
        source.get("form") or "",
        source.get("date") or "",
        source.get("url") or "",
    ]
    return "\n".join(p for p in parts if p)


def index_sources(session: Session, company: str, sources: list[dict[str, Any]]) -> int:
    if not sources:
        return 0

    company_key = company.strip().upper()
    added = 0

    for source in sources:
        url = source.get("url") or ""
        if not url:
            continue

        exists = session.execute(
            select(Document.id).where(
                Document.company == company_key,
                Document.url == url,
            )
        ).scalar_one_or_none()
        if exists:
            continue

        content = _source_text(source)
        session.add(
            Document(
                id=uuid.uuid4(),
                company=company_key,
                source=source.get("source", "unknown"),
                title=source.get("title") or source.get("form") or "untitled",
                url=url,
                content=content,
                embedding=embed_text(content),
            )
        )
        added += 1

    session.flush()
    logger.debug("indexed %s new docs for %s", added, company_key)
    return added


def search_docs(
    session: Session,
    company: str,
    query: str,
    limit: int = 5,
) -> list[dict[str, Any]]:
    company_key = company.strip().upper()
    query_embedding = embed_text(query)
    if not query_embedding:
        return []

    rows = session.scalars(
        select(Document)
        .where(
            Document.company == company_key,
            Document.embedding.isnot(None),
        )
        .order_by(Document.embedding.cosine_distance(query_embedding))
        .limit(limit)
    ).all()

    return [
        {
            "source": "vector_store",
            "title": doc.title,
            "url": doc.url,
            "snippet": doc.content[:500],
            "origin": doc.source,
        }
        for doc in rows
    ]
